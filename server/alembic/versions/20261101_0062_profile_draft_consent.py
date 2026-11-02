"""Retain private consent evidence and its tab in profile completion drafts."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

from alembic import op

revision = "20261101_0062"
down_revision = "20261101_0061"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "profile_setup_drafts",
        sa.Column("consent_file_id", pg.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_profile_draft_consent_file",
        "profile_setup_drafts",
        "files",
        ["consent_file_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_profile_setup_drafts_consent_file_id",
        "profile_setup_drafts",
        ["consent_file_id"],
    )
    op.drop_constraint("ck_profile_setup_draft_step", "profile_setup_drafts")
    op.create_check_constraint(
        "ck_profile_setup_draft_step",
        "profile_setup_drafts",
        "step IN ('personal','organization','consent','review')",
    )


def downgrade() -> None:
    raise RuntimeError(
        "Restore a verified backup; retained consent drafts and evidence must not be discarded."
    )
