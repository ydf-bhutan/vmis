"""Store nationality separately from residence and record CID availability."""

import sqlalchemy as sa

from alembic import op

revision = "20261119_0108"
down_revision = "20261119_0107"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "user_profiles", sa.Column("nationality_country_id", sa.UUID(), nullable=True)
    )
    op.add_column(
        "user_profiles", sa.Column("cid_status", sa.String(20), nullable=True)
    )
    op.create_foreign_key(
        "fk_profile_nationality_country",
        "user_profiles",
        "countries",
        ["nationality_country_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    # Preserve valid existing CID numbers; never infer nationality from residence.
    op.execute("UPDATE user_profiles SET cid_status = 'HAS_CID' WHERE cid IS NOT NULL")
    op.create_check_constraint(
        "ck_user_profile_cid_state",
        "user_profiles",
        "((cid_status IS NULL AND cid IS NULL) OR (cid_status = 'HAS_CID' AND cid IS NOT NULL AND cid ~ '^[0-9]{11}$') OR (cid_status = 'NO_CID' AND cid IS NULL)) IS TRUE",
    )


def downgrade() -> None:
    op.drop_constraint("ck_user_profile_cid_state", "user_profiles", type_="check")
    op.drop_constraint(
        "fk_profile_nationality_country", "user_profiles", type_="foreignkey"
    )
    op.drop_column("user_profiles", "cid_status")
    op.drop_column("user_profiles", "nationality_country_id")
