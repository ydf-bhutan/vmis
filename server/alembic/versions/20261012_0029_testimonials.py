"""Testimonials submissions and moderation."""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261012_0029"
down_revision = "20261012_0028"
branch_labels = depends_on = None


PERMISSIONS = {
    "testimonials.read_own": (
        "Read own testimonials",
        "View testimonial submissions created by the signed-in user.",
    ),
    "testimonials.create_own": (
        "Submit testimonials",
        "Create a testimonial about Y-VIA experiences and lessons learned.",
    ),
    "testimonials.read_all": (
        "Review all testimonials",
        "View testimonials submitted by volunteers and coordinators.",
    ),
    "testimonials.publish": (
        "Publish testimonials",
        "Publish approved testimonials.",
    ),
    "testimonials.reject": (
        "Reject testimonials",
        "Reject submitted testimonials.",
    ),
    "testimonials.unpublish": (
        "Unpublish testimonials",
        "Remove a published testimonial from publication.",
    ),
}


def upgrade():
    op.create_table(
        "testimonials",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "submitter_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("related_activity", sa.String(200)),
        sa.Column("experience_description", sa.Text(), nullable=False),
        sa.Column("lessons_learned", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="PENDING"),
        sa.Column(
            "status_changed_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("status_changed_at", sa.DateTime(timezone=True)),
        sa.Column("published_at", sa.DateTime(timezone=True)),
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
            "status IN ('PENDING','PUBLISHED','REJECTED','UNPUBLISHED')",
            name="ck_testimonials_status",
        ),
        sa.CheckConstraint(
            "length(btrim(title)) BETWEEN 1 AND 200",
            name="ck_testimonials_title",
        ),
        sa.CheckConstraint(
            "length(btrim(experience_description)) BETWEEN 1 AND 10000",
            name="ck_testimonials_experience",
        ),
        sa.CheckConstraint(
            "length(btrim(lessons_learned)) BETWEEN 1 AND 10000",
            name="ck_testimonials_lessons",
        ),
        sa.CheckConstraint(
            "related_activity IS NULL OR "
            "length(btrim(related_activity)) BETWEEN 1 AND 200",
            name="ck_testimonials_related_activity",
        ),
    )
    op.create_index(
        "ix_testimonials_submitter_user_id", "testimonials", ["submitter_user_id"]
    )
    op.create_index(
        "ix_testimonials_status_created_at", "testimonials", ["status", "created_at"]
    )
    op.create_table(
        "testimonial_status_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "testimonial_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("testimonials.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "actor_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("from_status", sa.String(20)),
        sa.Column("to_status", sa.String(20), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "from_status IS NULL OR "
            "from_status IN ('PENDING','PUBLISHED','REJECTED','UNPUBLISHED')",
            name="ck_testimonial_events_from_status",
        ),
        sa.CheckConstraint(
            "to_status IN ('PENDING','PUBLISHED','REJECTED','UNPUBLISHED')",
            name="ck_testimonial_events_to_status",
        ),
    )
    op.create_index(
        "ix_testimonial_status_events_testimonial_id",
        "testimonial_status_events",
        ["testimonial_id"],
    )

    permissions = sa.table(
        "permissions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
        sa.column("description", sa.String()),
        sa.column("category", sa.String()),
        sa.column("module", sa.String()),
    )
    for code, (name, description) in PERMISSIONS.items():
        op.execute(
            postgresql.insert(permissions)
            .values(
                id=uuid.uuid4(),
                code=code,
                name=name,
                description=description,
                category="Organization & Administration",
                module="testimonials",
            )
            .on_conflict_do_nothing(index_elements=["code"])
        )
    grants = {
        "ADMIN": set(PERMISSIONS),
        "VOLUNTEER": {"testimonials.read_own", "testimonials.create_own"},
        "CLUSTER_COORDINATOR": {"testimonials.read_own", "testimonials.create_own"},
        "DZONGKHAG_COORDINATOR": {"testimonials.read_own", "testimonials.create_own"},
    }
    for role_code, permission_codes in grants.items():
        for code in permission_codes:
            op.execute(
                sa.text(
                    "INSERT INTO role_permissions (role_id,permission_id) "
                    "SELECT r.id,p.id FROM roles r CROSS JOIN permissions p "
                    "WHERE r.code=:role_code AND p.code=:code ON CONFLICT DO NOTHING"
                ).bindparams(role_code=role_code, code=code)
            )


def downgrade():
    codes = ",".join(f"'{code}'" for code in PERMISSIONS)
    op.execute(
        sa.text(
            "DELETE FROM role_permissions WHERE permission_id IN "
            f"(SELECT id FROM permissions WHERE code IN ({codes}))"
        )
    )
    op.execute(sa.text(f"DELETE FROM permissions WHERE code IN ({codes})"))
    op.drop_table("testimonial_status_events")
    op.drop_table("testimonials")
