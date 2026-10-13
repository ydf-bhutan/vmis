"""Create events, impact links, event documents, and approval history."""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261009_0024"
down_revision = "20261009_0023"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("event_type_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("event_types.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True)),
        sa.Column("end_at", sa.DateTime(timezone=True)),
        sa.Column("registration_closes_at", sa.DateTime(timezone=True)),
        sa.Column("participation_format", sa.String(20), nullable=False, server_default="IN_PERSON"),
        sa.Column("venue_name", sa.String(255)),
        sa.Column("address", sa.Text()),
        sa.Column("capacity", sa.Integer()),
        sa.Column("min_age", sa.Integer()),
        sa.Column("max_age", sa.Integer()),
        sa.Column("allowed_gender", sa.String(20), nullable=False, server_default="ALL"),
        sa.Column("allowance_provided", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("visibility_scope", sa.String(30), nullable=False, server_default="ALL_VOLUNTEERS"),
        sa.Column("status", sa.String(30), nullable=False, server_default="DRAFT"),
        sa.Column("approval_status", sa.String(20), nullable=False, server_default="NOT_SUBMITTED"),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("cancelled_at", sa.DateTime(timezone=True)),
        sa.Column("cancellation_reason", sa.Text()),
        sa.Column("archived_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("length(btrim(title)) BETWEEN 1 AND 255", name="ck_events_title"),
        sa.CheckConstraint("description IS NULL OR length(description) <= 10000", name="ck_events_description"),
        sa.CheckConstraint("participation_format IN ('IN_PERSON','VIRTUAL','HYBRID')", name="ck_events_format"),
        sa.CheckConstraint("allowed_gender IN ('ALL','FEMALE','MALE','OTHER')", name="ck_events_allowed_gender"),
        sa.CheckConstraint("visibility_scope IN ('ALL_VOLUNTEERS','RESTRICTED')", name="ck_events_visibility"),
        sa.CheckConstraint("status IN ('DRAFT','PENDING_APPROVAL','OPEN','REJECTED','CANCELLED','ARCHIVED')", name="ck_events_status"),
        sa.CheckConstraint("approval_status IN ('NOT_SUBMITTED','PENDING','APPROVED','REJECTED')", name="ck_events_approval_status"),
        sa.CheckConstraint("capacity IS NULL OR capacity BETWEEN 1 AND 50000", name="ck_events_capacity"),
        sa.CheckConstraint("min_age IS NULL OR min_age BETWEEN 0 AND 120", name="ck_events_min_age"),
        sa.CheckConstraint("max_age IS NULL OR max_age BETWEEN 0 AND 120", name="ck_events_max_age"),
        sa.CheckConstraint("start_at IS NULL OR end_at IS NULL OR end_at > start_at", name="ck_events_time_order"),
    )
    op.create_index("ix_events_status", "events", ["status"])
    op.create_index("ix_events_event_type_id", "events", ["event_type_id"])
    op.create_index("ix_events_created_by_user_id", "events", ["created_by_user_id"])
    op.create_index("ix_events_status_start", "events", ["status", "start_at"])
    op.create_index("ix_events_creator_created", "events", ["created_by_user_id", "created_at"])

    for table, column, target in (
        ("event_required_skills", "skill_id", "skills.id"),
        ("event_focus_areas", "focus_area_id", "focus_areas.id"),
        ("event_sdgs", "sdg_id", "sdgs.id"),
        ("event_gnh_pillars", "gnh_pillar_id", "gnh_pillars.id"),
    ):
        op.create_table(
            table,
            sa.Column("event_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("events.id", ondelete="CASCADE"), primary_key=True),
            sa.Column(column, postgresql.UUID(as_uuid=True), sa.ForeignKey(target, ondelete="RESTRICT"), primary_key=True),
            *( [sa.Column("is_required", sa.Boolean(), nullable=False, server_default=sa.true())] if table == "event_required_skills" else [] ),
        )

    op.create_table(
        "event_files",
        sa.Column("event_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("events.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("file_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("files.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("uploaded_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "event_approval_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("submitted_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("reviewed_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("status", sa.String(20), nullable=False, server_default="PENDING"),
        sa.Column("comment", sa.String(2000)),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("status IN ('PENDING','APPROVED','REJECTED')", name="ck_event_approval_request_status"),
    )
    op.create_index("ix_event_approval_requests_event_id", "event_approval_requests", ["event_id"])
    op.create_index("ix_event_approval_requests_event_created", "event_approval_requests", ["event_id", "created_at"])
    op.create_table(
        "event_approval_actions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("approval_request_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("event_approval_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column("comment", sa.String(2000)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("action IN ('APPROVED','REJECTED')", name="ck_event_approval_action"),
    )
    op.create_index("ix_event_approval_actions_approval_request_id", "event_approval_actions", ["approval_request_id"])

    permissions = sa.table(
        "permissions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
        sa.column("description", sa.Text()),
        sa.column("category", sa.String()),
        sa.column("module", sa.String()),
    )
    definitions = (
        ("read", "Read events", "View and search events."),
        ("create", "Create events", "Create event drafts."),
        ("update", "Update events", "Update draft or rejected events."),
        ("publish", "Submit events for approval", "Submit events for approval and publication."),
        ("approve", "Approve events", "Approve or reject submitted events."),
        ("cancel", "Cancel events", "Cancel published events with a reason."),
        ("archive", "Archive events", "Archive completed or cancelled events."),
        ("delete", "Delete event drafts", "Delete unsubmitted event drafts."),
    )
    for action, name, description in definitions:
        code = f"events.{action}"
        op.execute(
            postgresql.insert(permissions)
            .values(
                id=uuid.uuid4(),
                code=code,
                name=name,
                description=description,
                category="Event Management",
                module="events",
            )
            .on_conflict_do_nothing(index_elements=["code"])
        )
        op.execute(
            sa.text(
                "INSERT INTO role_permissions (role_id, permission_id) "
                "SELECT r.id, p.id FROM roles r CROSS JOIN permissions p "
                f"WHERE r.code = 'ADMIN' AND p.code = '{code}' ON CONFLICT DO NOTHING"
            )
        )


def downgrade() -> None:
    codes = ",".join(f"'events.{action}'" for action in (
        "read", "create", "update", "publish", "approve", "cancel", "archive", "delete"
    ))
    op.execute(sa.text(
        "DELETE FROM role_permissions WHERE permission_id IN "
        f"(SELECT id FROM permissions WHERE code IN ({codes}))"
    ))
    op.execute(sa.text(f"DELETE FROM permissions WHERE code IN ({codes})"))
    op.drop_table("event_approval_actions")
    op.drop_table("event_approval_requests")
    op.drop_table("event_files")
    op.drop_table("event_gnh_pillars")
    op.drop_table("event_sdgs")
    op.drop_table("event_focus_areas")
    op.drop_table("event_required_skills")
    op.drop_index("ix_events_creator_created", table_name="events")
    op.drop_index("ix_events_status_start", table_name="events")
    op.drop_index("ix_events_created_by_user_id", table_name="events")
    op.drop_index("ix_events_event_type_id", table_name="events")
    op.drop_index("ix_events_status", table_name="events")
    op.drop_table("events")
