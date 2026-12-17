"""Version the default event certificate with reusable wording."""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "20261218_0168"
down_revision = "20261218_0167"
branch_labels = depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    bind.execute(sa.select(sa.func.pg_advisory_xact_lock(0x564D495343455254)))
    metadata = sa.MetaData()
    templates = sa.Table(
        "event_certificate_template_versions", metadata, autoload_with=bind
    )
    active = (
        bind.execute(
            sa.select(templates).where(
                templates.c.kind == "EVENT",
                templates.c.is_active.is_(True),
                templates.c.participation_text.in_(
                    (
                        "participated in",
                        "for volunteering with Young Volunteers In Action in",
                    )
                ),
            )
        )
        .mappings()
        .one_or_none()
    )
    if active is None:
        return

    assets = sa.Table("event_certificate_template_assets", metadata, autoload_with=bind)
    version = bind.scalar(sa.select(sa.func.max(templates.c.version))) or 0
    new_id = uuid.uuid4()
    values = dict(active)
    values.pop("created_at")
    values.pop("updated_at")
    values.update(
        id=new_id,
        version=version + 1,
        participation_text="in recognition of their volunteer service at",
    )
    bind.execute(
        sa.update(templates)
        .where(templates.c.id == active["id"])
        .values(is_active=False)
    )
    bind.execute(sa.insert(templates).values(values))
    bind.execute(
        sa.insert(assets).from_select(
            ["template_version_id", "file_id"],
            sa.select(sa.literal(new_id), assets.c.file_id).where(
                assets.c.template_version_id == active["id"]
            ),
        )
    )


def downgrade() -> None:
    # The new version is valid on older releases and may already be in use.
    # Keep it and its asset references so rollback preserves certificate history.
    pass
