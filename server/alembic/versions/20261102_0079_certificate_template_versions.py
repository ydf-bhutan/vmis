"""Add versioned event certificate templates."""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "20261102_0079"
down_revision = "20261102_0078"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "event_certificate_template_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("template_name", sa.String(120), nullable=False),
        sa.Column("brand_label", sa.String(120), nullable=False),
        sa.Column("certificate_title", sa.String(160), nullable=False),
        sa.Column("intro_text", sa.String(240), nullable=False),
        sa.Column("participation_text", sa.String(160), nullable=False),
        sa.Column("accent_color", sa.String(7), nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.CheckConstraint("version > 0", name="ck_event_certificate_template_version"),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version", name="uq_event_certificate_template_version"),
    )
    op.create_index(
        "uq_event_certificate_template_active",
        "event_certificate_template_versions",
        ["is_active"],
        unique=True,
        postgresql_where=sa.text("is_active = true"),
    )
    op.add_column(
        "events", sa.Column("certificate_template_version_id", sa.Uuid(), nullable=True)
    )
    op.create_foreign_key(
        "fk_events_certificate_template_version",
        "events",
        "event_certificate_template_versions",
        ["certificate_template_version_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    bind = op.get_bind()
    bind.execute(
        sa.text(
            "INSERT INTO event_certificate_template_versions "
            "(id, version, template_name, brand_label, certificate_title, intro_text, "
            "participation_text, accent_color, is_active) "
            "VALUES (:id, 1, 'VMIS participation', 'VMIS | VOLUNTEER PARTICIPATION', "
            "'Certificate of Participation', 'This certifies that', 'participated in', '#F58220', true)"
        ),
        {"id": uuid.uuid4()},
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_events_certificate_template_version", "events", type_="foreignkey"
    )
    op.drop_column("events", "certificate_template_version_id")
    op.drop_index(
        "uq_event_certificate_template_active",
        table_name="event_certificate_template_versions",
    )
    op.drop_table("event_certificate_template_versions")
