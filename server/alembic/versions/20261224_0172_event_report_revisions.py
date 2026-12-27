"""Track event report revisions and the first review boundary."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "20261224_0172"
down_revision = "20261218_0171"
branch_labels = depends_on = None


def upgrade() -> None:
    for name in (
        "first_review_at",
        "change_requested_at",
        "last_edited_at",
        "resubmitted_at",
    ):
        op.add_column("event_reports", sa.Column(name, sa.DateTime(timezone=True)))
    op.add_column(
        "event_reports",
        sa.Column(
            "submission_history",
            JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    # Resubmitting used to clear reviewed_at. Recover prior actions from the audit trail.
    op.execute("""
        UPDATE event_reports r SET last_edited_at = submitted_at,
            first_review_at = coalesce(
                (SELECT min(a.created_at) FROM audit_logs a
                 WHERE a.entity_type='event_report' AND a.entity_id=r.id
                   AND a.action IN ('forward','return','approve')),
                reviewed_at,
                CASE WHEN status IN ('RETURNED','APPROVED') OR returned_from_stage IS NOT NULL
                     THEN submitted_at END)
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Restore the pre-migration backup to preserve event report history."
    )
