import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context
from app.core.config import get_settings
from app.db.base import Base
from app.modules.announcements import models as announcement_models  # noqa: F401
from app.modules.auth import models as auth_models  # noqa: F401
from app.modules.badge_rules import models as badge_rule_models  # noqa: F401
from app.modules.coordinators import models as coordinator_models  # noqa: F401
from app.modules.emails import models as email_models  # noqa: F401
from app.modules.event_types import models as event_type_models  # noqa: F401
from app.modules.files import models as file_models  # noqa: F401
from app.modules.focus_areas import models as focus_area_models  # noqa: F401
from app.modules.gnh_pillars import models as gnh_pillar_models  # noqa: F401
from app.modules.locations import models as location_models  # noqa: F401
from app.modules.notifications import models as notification_models  # noqa: F401
from app.modules.occupations import models as occupation_models  # noqa: F401
from app.modules.onboarding import models as onboarding_models  # noqa: F401
from app.modules.organizations import models as organization_models  # noqa: F401
from app.modules.permissions import models as permission_models  # noqa: F401
from app.modules.qualifications import models as qualification_models  # noqa: F401
from app.modules.resource_categories import (
    models as resource_category_models,  # noqa: F401
)
from app.modules.resources import models as resource_models  # noqa: F401
from app.modules.roles import models as role_models  # noqa: F401
from app.modules.sdgs import models as sdg_models  # noqa: F401
from app.modules.skills import models as skill_models  # noqa: F401
from app.modules.testimonials import models as testimonial_models  # noqa: F401
from app.modules.users import models as user_models  # noqa: F401
from app.modules.volunteer_terms import models as volunteer_term_models  # noqa: F401
from app.modules.volunteers import models as volunteer_models  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

config.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))
target_metadata = Base.metadata


def include_object(obj, name, object_type, reflected, compare_to):
    # Migration archives preserve historical data but are intentionally not ORM tables.
    return not (object_type == "table" and name.startswith("legacy_"))


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        include_object=include_object,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_async_migrations())
