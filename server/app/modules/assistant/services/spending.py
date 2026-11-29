"""Reserve and reconcile VMIS's USD inference budget before paid model calls."""

import logging
import uuid
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from contextvars import ContextVar
from datetime import date, datetime
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings, VimoModelPrice
from app.db.session import get_session_factory
from app.modules.assistant.models import (
    AssistantMonthlySpend,
    AssistantSpendReservation,
)
from app.modules.assistant.services.usage import (
    database_now,
    limit_error,
    limit_settings,
    periods,
)

if TYPE_CHECKING:
    from app.modules.assistant.providers import ProviderConfig

MICROS_PER_CENT = 10_000
logger = logging.getLogger("uvicorn.error")
_scope: ContextVar[tuple[Settings, async_sessionmaker[AsyncSession]] | None] = (
    ContextVar("vimo_spending_scope", default=None)
)


def budget_exhausted(resets_at: datetime) -> HTTPException:
    logger.info("vimo_monthly_budget_exhausted")
    reset = resets_at.strftime("%d %b %Y")
    return limit_error(
        "vimo_monthly_budget",
        f"Vimo has reached its monthly inference budget. It resets at midnight Bhutan time on {reset}.",
        resets_at,
    )


@contextmanager
def budget_scope(
    settings: Settings, factory: async_sessionmaker[AsyncSession] | None = None
) -> Iterator[None]:
    token = _scope.set((settings, factory or get_session_factory()))
    try:
        yield
    finally:
        _scope.reset(token)


def cost(price: VimoModelPrice, input_tokens: int, output_tokens: int) -> int:
    numerator = (
        input_tokens * price.input_micros_per_million
        + output_tokens * price.output_micros_per_million
    )
    return (numerator + 999_999) // 1_000_000


def local_inference(settings: Settings, config: "ProviderConfig") -> bool:
    host = urlsplit(config.url).hostname
    return config.provider == "ollama" and (
        host in {"127.0.0.1", "::1", "localhost"}
        or (settings.vimo_guidance_private_network and host == "ollama")
    )


async def reserve(
    db: AsyncSession,
    settings: Settings,
    config: "ProviderConfig",
    reservation_id: uuid.UUID,
) -> VimoModelPrice | None:
    row = await limit_settings(db)
    budget = row.monthly_budget_cents if row else None
    price = (
        settings.vimo_openai_model_prices.get(config.model)
        if config.provider == "openai"
        else None
    )
    if price is None:
        if budget is not None:
            raise HTTPException(
                503,
                {
                    "code": "vimo_model_pricing_unavailable",
                    "message": "This Vimo model is unavailable under the configured spending limit.",
                },
            )
        return None
    now = await database_now(db)
    _, _, month, resets_at = periods(now)
    amount = cost(price, price.max_input_tokens, price.max_output_tokens)
    ceiling = budget * MICROS_PER_CENT if budget is not None else None
    if ceiling is not None and amount > ceiling:
        raise budget_exhausted(resets_at)
    # An already reserved call may have reached the provider. Never send it again.
    await db.execute(
        insert(AssistantMonthlySpend)
        .values(month=month, committed_micros=0)
        .on_conflict_do_nothing()
    )
    if (
        await db.scalar(
            insert(AssistantSpendReservation)
            .values(
                id=reservation_id, month=month, reserved_micros=amount, created_at=now
            )
            .on_conflict_do_nothing()
            .returning(AssistantSpendReservation.id)
        )
        is None
    ):
        raise HTTPException(
            409, "This inference call already has a spending reservation."
        )
    total = AssistantMonthlySpend
    statement = update(total).where(total.month == month)
    if ceiling is not None:
        statement = statement.where(total.committed_micros <= ceiling - amount)
    if (
        await db.scalar(
            statement.values(
                committed_micros=total.committed_micros + amount
            ).returning(total.committed_micros)
        )
        is None
    ):
        raise budget_exhausted(resets_at)
    return price


async def settle(db: AsyncSession, reservation_id: uuid.UUID, actual: int) -> None:
    charge = AssistantSpendReservation
    result = await db.execute(
        update(charge)
        .where(charge.id == reservation_id, charge.settled_micros.is_(None))
        .values(settled_micros=actual)
        .returning(charge.month, charge.reserved_micros)
    )
    reserved = result.tuples().one_or_none()
    if reserved is None:
        return
    month, amount = reserved
    await db.execute(
        update(AssistantMonthlySpend)
        .where(AssistantMonthlySpend.month == month)
        .values(
            committed_micros=AssistantMonthlySpend.committed_micros + actual - amount
        )
    )
    if actual > amount:
        logger.error("vimo_model_cost_bound_exceeded")


@asynccontextmanager
async def budgeted(config: "ProviderConfig") -> AsyncIterator[dict[str, int]]:
    context = _scope.get()
    usage: dict[str, int] = {}
    if context is None or local_inference(context[0], config):
        yield usage
        return
    settings, factory = context
    reservation_id = uuid.uuid4()
    async with factory() as db:
        price = await reserve(db, settings, config, reservation_id)
        await db.commit()
    if price is not None:
        logger.info("vimo_model_budget_reserved provider=%s", config.provider)
    # Failed, cancelled or interrupted calls keep the original bound.
    try:
        yield usage
    except KnownUnsent:
        if price is not None:
            await record_settlement(factory, reservation_id, 0)
        raise
    if price is None or not {"input", "output"}.issubset(usage):
        return
    await record_settlement(
        factory, reservation_id, cost(price, usage["input"], usage["output"])
    )


class KnownUnsent(Exception):
    """Transport confirmed the call never obtained a connection."""


async def record_settlement(factory, reservation_id: uuid.UUID, amount: int) -> None:
    try:
        async with factory() as db:
            await settle(db, reservation_id, amount)
            await db.commit()
    except SQLAlchemyError:
        logger.warning("vimo_spending_settlement_unavailable")


async def monthly_usage(db: AsyncSession, month: date) -> int:
    row = await db.get(AssistantMonthlySpend, month)
    return row.committed_micros if row else 0
