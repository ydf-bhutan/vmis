"""Separate shared programme portfolios from account administration."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261030_0054"
down_revision = "20261030_0053"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_portfolios",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "qualification_id",
            sa.Uuid(),
            sa.ForeignKey("qualifications.id", ondelete="RESTRICT"),
        ),
        sa.Column(
            "volunteer_term_id",
            sa.Uuid(),
            sa.ForeignKey("volunteer_terms.id", ondelete="RESTRICT"),
        ),
        sa.Column("skills", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("interests", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("education_details", sa.Text()),
        sa.Column("motivation", sa.Text()),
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
        sa.CheckConstraint(
            "jsonb_typeof(skills) = 'array' AND jsonb_array_length(skills) <= 50",
            name="ck_portfolio_skills",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(interests) = 'array' AND jsonb_array_length(interests) <= 50",
            name="ck_portfolio_interests",
        ),
        sa.CheckConstraint(
            "motivation IS NULL OR length(motivation) <= 2000",
            name="ck_portfolio_motivation",
        ),
        sa.CheckConstraint(
            "education_details IS NULL OR length(education_details) <= 2000",
            name="ck_portfolio_education",
        ),
    )
    for column in ("qualification_id", "volunteer_term_id"):
        op.create_index(f"ix_user_portfolios_{column}", "user_portfolios", [column])
    op.execute("""INSERT INTO user_portfolios
        (id,user_id,qualification_id,volunteer_term_id,skills,interests,education_details,motivation,created_at,updated_at)
        SELECT v.id,v.user_id,p.qualification_id,v.volunteer_term_id,v.skills,v.interests,v.education_details,v.motivation,v.created_at,v.updated_at
        FROM volunteer_profiles v LEFT JOIN user_profiles p ON p.user_id=v.user_id""")
    op.execute("""INSERT INTO user_portfolios (id,user_id,qualification_id)
        SELECT gen_random_uuid(),p.user_id,p.qualification_id FROM user_profiles p
        WHERE p.qualification_id IS NOT NULL ON CONFLICT (user_id) DO NOTHING""")
    op.drop_table("volunteer_profiles")
    op.drop_index("ix_user_profiles_qualification_id", table_name="user_profiles")
    op.drop_constraint(
        "fk_user_profiles_qualification", "user_profiles", type_="foreignkey"
    )
    for column in (
        "qualification_id",
        "qualification",
        "country",
        "volunteer_term",
        "organization",
        "dzongkhag",
        "gewog",
        "village",
    ):
        op.drop_column("user_profiles", column)


def downgrade() -> None:
    # This boundary removes obsolete duplicate strings. Restore from a backup if
    # rolling back an installation that already contains portfolio edits.
    raise RuntimeError("Shared portfolios require a database backup to roll back")
