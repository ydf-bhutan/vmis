"""Join the audit and event report branches and keep report history in its domain.

The report timeline used to read audit_logs. Audit rows now arrive through a
worker and can expire under the retention policy, so copy them once.
"""

import sqlalchemy as sa

from alembic import op

revision = "20261228_0175"
down_revision = ("20261220_0174", "20261227_0173")
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "event_report_actions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "report_id",
            sa.Uuid(),
            sa.ForeignKey("event_reports.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column(
            "actor_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")
        ),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "action IN ('submit','resubmit','return')",
            name="ck_event_report_actions_action",
        ),
    )
    op.create_index(
        "ix_event_report_actions_report_time",
        "event_report_actions",
        ["report_id", "occurred_at"],
    )
    # Include staged events that the audit worker has not promoted yet. audit_logs
    # no longer has an actor foreign key, so drop references to removed accounts.
    op.execute("""
        INSERT INTO event_report_actions (id, report_id, action, actor_user_id, occurred_at)
        SELECT a.id, r.id, a.action, u.id, a.created_at
        FROM (
            SELECT id, entity_type, entity_id, action, actor_user_id, created_at
            FROM audit_logs
            UNION ALL
            SELECT id, payload->>'entity_type', (payload->>'entity_id')::uuid,
                   payload->>'action', (payload->>'actor_user_id')::uuid,
                   (payload->>'created_at')::timestamptz
            FROM audit_outbox
            WHERE payload->>'entity_type' = 'event_report'
        ) a
        JOIN event_reports r ON r.id = a.entity_id
        LEFT JOIN users u ON u.id = a.actor_user_id
        WHERE a.entity_type = 'event_report'
          AND a.action IN ('submit','resubmit','return')
        ON CONFLICT (id) DO NOTHING
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Restore the pre-migration backup to preserve event report history."
    )
