"""Consolidate programme details into the existing one-to-one user profile."""

import sqlalchemy as sa

from alembic import op

revision = "20261129_0124"
down_revision = "20261128_0123"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column("user_profiles", sa.Column("programme_id", sa.Uuid()))
    for column in ("programme_created_at", "programme_updated_at"):
        op.add_column("user_profiles", sa.Column(column, sa.DateTime(timezone=True)))
    op.add_column("user_profiles", sa.Column("qualification_id", sa.Uuid()))
    op.add_column("user_profiles", sa.Column("education_details", sa.Text()))
    op.add_column("user_profiles", sa.Column("motivation", sa.Text()))

    # Prevent a legacy writer from changing a row between the copy and the drop.
    op.execute("LOCK TABLE user_portfolios IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        INSERT INTO user_profiles (
            user_id, programme_id, qualification_id, education_details, motivation,
            created_at, updated_at, programme_created_at, programme_updated_at
        )
        SELECT user_id, id, qualification_id, education_details, motivation,
               created_at, updated_at, created_at, updated_at
        FROM user_portfolios
        ON CONFLICT (user_id) DO UPDATE SET
            programme_id = EXCLUDED.programme_id,
            programme_created_at = EXCLUDED.programme_created_at,
            programme_updated_at = EXCLUDED.programme_updated_at,
            qualification_id = EXCLUDED.qualification_id,
            education_details = EXCLUDED.education_details,
            motivation = EXCLUDED.motivation
    """)
    op.create_unique_constraint(
        "uq_user_profiles_programme_id", "user_profiles", ["programme_id"]
    )
    op.create_foreign_key(
        "fk_user_profiles_qualification",
        "user_profiles",
        "qualifications",
        ["qualification_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_user_profiles_qualification_id", "user_profiles", ["qualification_id"]
    )
    op.create_check_constraint(
        "ck_user_profiles_motivation",
        "user_profiles",
        "motivation IS NULL OR length(motivation) <= 2000",
    )
    op.create_check_constraint(
        "ck_user_profiles_education",
        "user_profiles",
        "education_details IS NULL OR length(education_details) <= 2000",
    )
    op.create_check_constraint(
        "ck_user_profiles_programme_identity",
        "user_profiles",
        "(programme_id IS NULL AND programme_created_at IS NULL "
        "AND programme_updated_at IS NULL AND qualification_id IS NULL "
        "AND education_details IS NULL AND motivation IS NULL) "
        "OR (programme_id IS NOT NULL AND programme_created_at IS NOT NULL "
        "AND programme_updated_at IS NOT NULL)",
    )
    op.drop_table("user_portfolios")


def downgrade() -> None:
    raise RuntimeError(
        "Restore the pre-merge backup to recover the original separate profile and portfolio tables"
    )
