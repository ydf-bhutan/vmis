"""Transactional revision tokens for public read projections."""

from sqlalchemy import (
    BigInteger,
    Column,
    SmallInteger,
    String,
    Table,
    Uuid,
    cast,
    func,
    literal,
    select,
)
from sqlalchemy.dialects.postgresql import ARRAY, aggregate_order_by
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base

revisions = Table(
    "read_cache_revisions",
    Base.metadata,
    Column("domain", String(32), primary_key=True),
    Column("shard", SmallInteger, primary_key=True),
    Column("revision", Uuid, nullable=False),
)
Table(
    "read_cache_changes",
    Base.metadata,
    Column("transaction_id", BigInteger, primary_key=True, autoincrement=False),
    Column("domains", ARRAY(String(32)), nullable=False),
)


async def cache_revision(db: AsyncSession, domain: str) -> str | None:
    return await db.scalar(
        select(
            func.md5(
                func.string_agg(
                    cast(revisions.c.revision, String),
                    aggregate_order_by(literal(""), revisions.c.shard),
                )
            )
        ).where(revisions.c.domain == domain)
    )
