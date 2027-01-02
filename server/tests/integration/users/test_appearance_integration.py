"""Personal appearance settings with real migrated PostgreSQL."""

import pytest
from sqlalchemy import select, update

from app.modules.users.models import User
from tests.support import onboarding as flows

pytestmark = [pytest.mark.asyncio, pytest.mark.database]
workflow = flows.workflow

CHOICE = {
    "theme": "dark",
    "text_size": "large",
    "reduce_motion": True,
    "seasonal_effects": True,
    "season": "summer",
}


async def saved(w, as_user="volunteer"):
    return (await flows.call(w, "GET", "/auth/me", as_user=as_user))["appearance"]


async def test_each_account_keeps_its_own_appearance(workflow):
    w = workflow
    assert await saved(w) is None
    changed_at = select(User.updated_at).where(User.id == w["users"]["volunteer"])
    before = await w["db"].scalar(changed_at)
    assert (
        await flows.call(w, "PUT", "/me/appearance", CHOICE, as_user="volunteer")
        == CHOICE
    )
    assert await w["db"].scalar(changed_at) == before
    assert await saved(w) == CHOICE
    assert await saved(w, "other_volunteer") is None
    await flows.call(
        w, "PUT", "/me/appearance", CHOICE, as_user="anonymous", expected=401
    )


@pytest.mark.parametrize(
    "body",
    [
        {**CHOICE, "theme": "neon"},
        {**CHOICE, "text_size": 40},
        {**CHOICE, "season": "monsoon"},
        {**CHOICE, "user_id": "someone-else"},
        {"theme": "dark"},
    ],
)
async def test_rejects_unknown_or_incomplete_choices(workflow, body):
    w = workflow
    await flows.call(
        w, "PUT", "/me/appearance", body, as_user="volunteer", expected=422
    )


async def test_an_unreadable_saved_value_does_not_block_sign_in(workflow):
    w = workflow
    await w["db"].execute(
        update(User)
        .where(User.id == w["users"]["volunteer"])
        .values(appearance={"theme": "retired"})
    )
    await w["db"].commit()
    assert await saved(w) is None


async def test_a_choice_saved_before_seasonal_effects_keeps_working(workflow):
    w = workflow
    older = {key: CHOICE[key] for key in ("theme", "text_size", "reduce_motion")}
    await w["db"].execute(
        update(User).where(User.id == w["users"]["volunteer"]).values(appearance=older)
    )
    await w["db"].commit()
    assert await saved(w) == {**older, "seasonal_effects": False, "season": "auto"}
