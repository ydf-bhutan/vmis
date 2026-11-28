"""Store reviewed public coordinator profiles and audit history."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261119_0110"
down_revision = "20261119_0109"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "public_coordinator_profiles",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("public_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), server_default="0", nullable=False),
        sa.Column("draft_revision_id", sa.Uuid(), nullable=True),
        sa.Column("published_revision_id", sa.Uuid(), nullable=True),
        sa.Column("is_published", sa.Boolean(), server_default="false", nullable=False),
        sa.CheckConstraint(
            "NOT is_published OR published_revision_id IS NOT NULL",
            name="ck_public_coordinator_publication",
        ),
        sa.CheckConstraint("version >= 0", name="ck_public_coordinator_version"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("user_id"),
        sa.UniqueConstraint("public_id"),
    )
    op.create_table(
        "public_coordinator_revisions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("portrait_file_id", sa.Uuid(), nullable=True),
        sa.Column("introduction", sa.Text(), nullable=False),
        sa.Column("quote", sa.String(length=600), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("feedback", sa.String(length=2000), nullable=True),
        sa.Column("created_by_user_id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('DRAFT','PENDING','APPROVED','CHANGES_REQUESTED','REJECTED')",
            name="ck_public_coordinator_review",
        ),
        sa.CheckConstraint(
            "length(introduction) <= 1200", name="ck_public_coordinator_intro"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["portrait_file_id"], ["files.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["public_coordinator_profiles.user_id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id", "id", name="uq_public_coordinator_revision_owner"
        ),
        sa.UniqueConstraint("user_id", "number", name="uq_public_coordinator_revision"),
    )
    op.create_index(
        op.f("ix_public_coordinator_revisions_user_id"),
        "public_coordinator_revisions",
        ["user_id"],
        unique=False,
    )
    op.create_table(
        "public_coordinator_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("revision_id", sa.Uuid(), nullable=True),
        sa.Column("actor_user_id", sa.UUID(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=30), nullable=False),
        sa.Column("feedback", sa.String(length=2000), nullable=True),
        sa.Column("snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["user_id", "revision_id"],
            ["public_coordinator_revisions.user_id", "public_coordinator_revisions.id"],
            name="fk_public_coordinator_event_revision_owner",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["public_coordinator_profiles.user_id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id", "version", name="uq_public_coordinator_event_version"
        ),
    )
    op.create_index(
        op.f("ix_public_coordinator_events_user_id"),
        "public_coordinator_events",
        ["user_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_public_coordinator_draft",
        "public_coordinator_profiles",
        "public_coordinator_revisions",
        ["user_id", "draft_revision_id"],
        ["user_id", "id"],
        use_alter=True,
    )
    op.create_foreign_key(
        "fk_public_coordinator_published",
        "public_coordinator_profiles",
        "public_coordinator_revisions",
        ["user_id", "published_revision_id"],
        ["user_id", "id"],
        use_alter=True,
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_public_coordinator_draft", "public_coordinator_profiles", type_="foreignkey"
    )
    op.drop_constraint(
        "fk_public_coordinator_published",
        "public_coordinator_profiles",
        type_="foreignkey",
    )
    op.drop_table("public_coordinator_events")
    op.drop_table("public_coordinator_revisions")
    op.drop_table("public_coordinator_profiles")
