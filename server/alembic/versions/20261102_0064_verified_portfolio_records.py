"""Normalized skills/achievements, private evidence and review history.

Unverified free-text skills are removed; no legacy claim is treated as approved.
"""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

from alembic import op

revision = "20261102_0064"
down_revision = "20261101_0063"
branch_labels = depends_on = None


def timestamps():
    return [
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    ]


def upgrade() -> None:
    op.create_table(
        "achievement_categories",
        *timestamps(),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.String(1000)),
        sa.Column("entry_limit", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.CheckConstraint(
            "length(btrim(name)) BETWEEN 1 AND 100", name="ck_achievement_category_name"
        ),
        sa.CheckConstraint(
            "entry_limit BETWEEN 1 AND 20", name="ck_achievement_category_limit"
        ),
    )
    op.create_index(
        "uq_achievement_category_name",
        "achievement_categories",
        [sa.text("lower(btrim(name))")],
        unique=True,
    )
    op.create_table(
        "portfolio_records",
        *timestamps(),
        sa.Column(
            "user_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("request_id", pg.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column(
            "skill_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("skills.id", ondelete="RESTRICT"),
        ),
        sa.Column(
            "category_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("achievement_categories.id", ondelete="RESTRICT"),
        ),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("issuer", sa.String(200)),
        sa.Column("achieved_on", sa.Date()),
        sa.Column(
            "document_file_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("files.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("status", sa.String(24), nullable=False, server_default="PENDING"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column(
            "reviewed_by_user_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("review_comment", sa.String(2000)),
        sa.Column("review_comment_html", sa.Text()),
        sa.UniqueConstraint(
            "user_id", "request_id", name="uq_portfolio_record_request"
        ),
        sa.CheckConstraint(
            "(kind = 'SKILL' AND skill_id IS NOT NULL AND category_id IS NULL) OR (kind = 'ACHIEVEMENT' AND skill_id IS NULL AND category_id IS NOT NULL)",
            name="ck_portfolio_record_kind",
        ),
        sa.CheckConstraint(
            "status IN ('PENDING','REVISION_REQUIRED','APPROVED','REJECTED','WITHDRAWN')",
            name="ck_portfolio_record_status",
        ),
        sa.CheckConstraint("version > 0", name="ck_portfolio_record_version"),
        sa.CheckConstraint(
            "length(btrim(title)) BETWEEN 1 AND 255", name="ck_portfolio_record_title"
        ),
        sa.CheckConstraint(
            "description IS NULL OR length(description) <= 2000",
            name="ck_portfolio_record_description",
        ),
    )
    for column in ("user_id", "skill_id", "category_id", "document_file_id"):
        op.create_index(f"ix_portfolio_records_{column}", "portfolio_records", [column])
    op.create_index(
        "ix_portfolio_record_queue",
        "portfolio_records",
        ["status", "submitted_at", "id"],
    )
    op.create_index(
        "uq_portfolio_record_skill",
        "portfolio_records",
        ["user_id", "skill_id"],
        unique=True,
        postgresql_where=sa.text(
            "kind = 'SKILL' AND status IN ('PENDING','REVISION_REQUIRED','APPROVED')"
        ),
    )
    op.create_table(
        "portfolio_record_actions",
        *timestamps(),
        sa.Column(
            "record_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("portfolio_records.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "actor_user_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("action", sa.String(30), nullable=False),
        sa.Column("comment", sa.String(2000)),
        sa.Column("comment_html", sa.Text()),
        sa.Column(
            "document_file_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("files.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("snapshot", pg.JSONB(), nullable=False),
    )
    op.create_index(
        "ix_portfolio_record_actions_record_id",
        "portfolio_record_actions",
        ["record_id"],
    )
    op.drop_constraint("ck_portfolio_skills", "user_portfolios", type_="check")
    op.drop_column("user_portfolios", "skills")
    categories = sa.table(
        "achievement_categories",
        sa.column("id", pg.UUID()),
        sa.column("name", sa.String()),
        sa.column("description", sa.String()),
    )
    op.bulk_insert(
        categories,
        [
            {"id": uuid.uuid4(), "name": name, "description": description}
            for name, description in (
                (
                    "Leadership",
                    "Leadership roles, team guidance and youth representation.",
                ),
                (
                    "Community service",
                    "Community contributions, social action and volunteering recognition.",
                ),
                (
                    "Academic & learning",
                    "Academic awards, completed courses and learning certificates.",
                ),
                (
                    "Sports",
                    "Sporting participation, qualifications and competitive achievements.",
                ),
                (
                    "Arts & culture",
                    "Creative work, cultural contributions and performance recognition.",
                ),
                (
                    "Innovation & technology",
                    "Projects, competitions and technical accomplishments.",
                ),
            )
        ],
    )
    # Install reviewed default grants as part of deployment, including existing roles.
    bind = op.get_bind()
    definitions = {
        "portfolio_records.read_all": (
            "View all skills and achievements",
            "Read private skill and achievement submissions.",
        ),
        "portfolio_records.review_all": (
            "Review all skills and achievements",
            "Review any other user's submissions, including coordinators.",
        ),
        "portfolio_records.read_scoped": (
            "View scoped skills and achievements",
            "Read submissions within current coordinator assignments.",
        ),
        "portfolio_records.review_scoped": (
            "Review scoped skills and achievements",
            "Review volunteer submissions within current coordinator assignments.",
        ),
        "achievement_categories.manage": (
            "Manage achievement categories",
            "Manage categories, availability and per-user achievement limits.",
        ),
    }
    for code, (name, description) in definitions.items():
        identifier = uuid.uuid4()
        bind.execute(
            sa.text(
                "INSERT INTO permissions (id, code, name, description, category, module, is_active) VALUES (:id, :code, :name, :description, :category, :module, true) ON CONFLICT (code) DO NOTHING"
            ),
            {
                "id": identifier,
                "code": code,
                "name": name,
                "description": description,
                "category": "Categories & Frameworks"
                if code.startswith("achievement_categories.")
                else "People",
                "module": code.split(".")[0],
            },
        )
        roles = ["ADMIN"] + (
            ["CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"]
            if code.endswith("_scoped")
            else []
        )
        for role in roles:
            bind.execute(
                sa.text(
                    "INSERT INTO role_permissions (role_id, permission_id) SELECT r.id, p.id FROM roles r CROSS JOIN permissions p WHERE r.code = :role AND p.code = :code ON CONFLICT DO NOTHING"
                ),
                {"role": role, "code": code},
            )


def downgrade() -> None:
    raise RuntimeError(
        "Restore a verified backup; approved evidence and review history must be retained."
    )
