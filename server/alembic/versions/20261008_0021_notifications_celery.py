"""Shared notification inbox and Celery publication leases; preserves existing mail state."""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261008_0021"
down_revision = "20261008_0020"
branch_labels = depends_on = None


def upgrade():
    op.add_column(
        "email_jobs",
        sa.Column("priority", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "email_jobs", sa.Column("broker_token", postgresql.UUID(as_uuid=True))
    )
    op.add_column(
        "email_jobs", sa.Column("broker_lease_until", sa.DateTime(timezone=True))
    )
    op.execute(
        "UPDATE email_jobs SET priority=2 WHERE template_name IN ('ACCOUNT_ACTION','EMAIL_VERIFICATION')"
    )
    op.create_index(
        "ix_email_jobs_broker_due",
        "email_jobs",
        [sa.text("priority DESC"), "available_at", "id"],
        postgresql_where=sa.text("status='PENDING'"),
    )
    op.create_index(
        "ix_email_jobs_broker_inflight",
        "email_jobs",
        ["broker_lease_until"],
        postgresql_where=sa.text("broker_lease_until IS NOT NULL"),
    )
    op.add_column(
        "workflow_events",
        sa.Column("notification_cursor", postgresql.UUID(as_uuid=True)),
    )
    op.add_column(
        "workflow_events",
        sa.Column(
            "notification_recipient_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.execute(
        "\nCREATE TABLE notification_messages (\n\tidempotency_key VARCHAR(200) NOT NULL, \n\tfingerprint VARCHAR(64) NOT NULL, \n\ttype VARCHAR(100) NOT NULL, \n\tcategory VARCHAR(30) NOT NULL, \n\ttitle VARCHAR(200) NOT NULL, \n\tbody TEXT NOT NULL, \n\taction_path VARCHAR(1000), \n\temail_subject VARCHAR(200), \n\temail_body TEXT, \n\tchannels JSONB NOT NULL, \n\texpires_at TIMESTAMP WITH TIME ZONE, \n\tworkflow_event_id UUID, \n\tid UUID NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tPRIMARY KEY (id), \n\tCONSTRAINT ck_notification_category CHECK (category IN ('SYSTEM','WORKFLOW','EVENT','RECOGNITION')), \n\tUNIQUE (idempotency_key)\n)\n\n"
    )
    op.execute(
        "\nCREATE TABLE notification_preferences (\n\tuser_id UUID NOT NULL, \n\tcategory VARCHAR(30) NOT NULL, \n\tin_app BOOLEAN DEFAULT true NOT NULL, \n\temail BOOLEAN DEFAULT true NOT NULL, \n\tid UUID NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tPRIMARY KEY (id), \n\tCONSTRAINT uq_notification_preference UNIQUE (user_id, category), \n\tCONSTRAINT ck_notification_preference_category CHECK (category IN ('WORKFLOW','EVENT','RECOGNITION')), \n\tFOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE\n)\n\n"
    )
    op.execute(
        "\nCREATE TABLE notification_receipts (\n\tmessage_id UUID NOT NULL, \n\tuser_id UUID NOT NULL, \n\tin_app BOOLEAN DEFAULT true NOT NULL, \n\tread_at TIMESTAMP WITH TIME ZONE, \n\tdismissed_at TIMESTAMP WITH TIME ZONE, \n\tsignaled_at TIMESTAMP WITH TIME ZONE, \n\temail_job_id UUID, \n\tid UUID NOT NULL, \n\tcreated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tupdated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, \n\tPRIMARY KEY (id), \n\tCONSTRAINT uq_notification_recipient UNIQUE (message_id, user_id), \n\tFOREIGN KEY(message_id) REFERENCES notification_messages (id) ON DELETE CASCADE, \n\tFOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, \n\tFOREIGN KEY(email_job_id) REFERENCES email_jobs (id) ON DELETE SET NULL\n)\n\n"
    )
    op.execute(
        "CREATE INDEX ix_notification_inbox ON notification_receipts (user_id, created_at, id) WHERE in_app AND dismissed_at IS NULL"
    )
    op.execute(
        "CREATE INDEX ix_notification_signals ON notification_receipts (created_at) WHERE in_app AND signaled_at IS NULL"
    )
    op.execute(
        "CREATE INDEX ix_notification_unread ON notification_receipts (user_id) WHERE in_app AND read_at IS NULL AND dismissed_at IS NULL"
    )
    permissions = sa.table(
        "permissions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        *[
            sa.column(key, sa.String())
            for key in ("code", "name", "description", "category", "module")
        ],
    )
    for action, label in (
        ("send", "Send notifications"),
        ("manage", "Manage notification delivery"),
    ):
        code = "notifications." + action
        op.execute(
            postgresql.insert(permissions)
            .values(
                id=uuid.uuid4(),
                code=code,
                name=label,
                description=label + " for authorized system users.",
                category="Organization & Administration",
                module="notifications",
            )
            .on_conflict_do_nothing(index_elements=["code"])
        )
        op.execute(
            sa.text(
                "INSERT INTO role_permissions (role_id,permission_id) SELECT r.id,p.id FROM roles r CROSS JOIN permissions p WHERE r.code='ADMIN' AND p.code='"
                + code
                + "' ON CONFLICT DO NOTHING"
            )
        )


def downgrade():
    # Notification history must be explicitly exported/cleared in a disposable DB.
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM notification_receipts")):
        raise RuntimeError("Refusing to discard notification history")
    op.drop_table("notification_receipts")
    op.drop_table("notification_preferences")
    op.drop_table("notification_messages")
    op.execute(
        sa.text(
            "DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE code IN ('notifications.send','notifications.manage'))"
        )
    )
    op.execute(
        sa.text(
            "DELETE FROM permissions WHERE code IN ('notifications.send','notifications.manage')"
        )
    )
    op.drop_column("workflow_events", "notification_recipient_count")
    op.drop_column("workflow_events", "notification_cursor")
    op.drop_index("ix_email_jobs_broker_due", table_name="email_jobs")
    op.drop_index("ix_email_jobs_broker_inflight", table_name="email_jobs")
    for column in ("priority", "broker_token", "broker_lease_until"):
        op.drop_column("email_jobs", column)
