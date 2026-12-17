"""Let staff add testimonials they collected on someone's behalf.

Stories gathered at events, in interviews or from partners have no VMIS
account behind them. Such a testimonial has no submitter; it carries the
author's name and role as shown on the landing page, who added it, and when
the person who added it confirmed the author agreed to public use. Rows from
volunteers and coordinators are unchanged. Lessons learned stay required for
those submissions only.

``testimonials.create`` is a new operation in the code catalog. Roles hold
permission groups, and "Review and publish testimonials" (``testimonials.*``)
already includes it, so no permission or role rows change here.
"""

import sqlalchemy as sa

from alembic import op

revision = "20261217_0165"
down_revision = "20261217_0164"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("testimonials", sa.Column("author_name", sa.String(120)))
    op.add_column("testimonials", sa.Column("author_role", sa.String(120)))
    op.add_column(
        "testimonials",
        sa.Column(
            "created_by_user_id",
            sa.Uuid(),
            sa.ForeignKey(
                "users.id",
                ondelete="SET NULL",
                name="fk_testimonials_created_by_user_id_users",
            ),
        ),
    )
    op.add_column(
        "testimonials",
        sa.Column("consent_confirmed_at", sa.DateTime(timezone=True)),
    )
    op.alter_column("testimonials", "submitter_user_id", nullable=True)
    op.alter_column("testimonials", "lessons_learned", nullable=True)
    op.create_check_constraint(
        "ck_testimonials_author",
        "testimonials",
        "submitter_user_id IS NOT NULL OR ("
        "author_name IS NOT NULL AND author_role IS NOT NULL "
        "AND consent_confirmed_at IS NOT NULL)",
    )
    op.create_check_constraint(
        "ck_testimonials_author_text",
        "testimonials",
        "(author_name IS NULL OR length(btrim(author_name)) BETWEEN 1 AND 120) "
        "AND (author_role IS NULL OR length(btrim(author_role)) BETWEEN 1 AND 120)",
    )
    op.create_check_constraint(
        "ck_testimonials_submitter_lessons",
        "testimonials",
        "submitter_user_id IS NULL OR lessons_learned IS NOT NULL",
    )


def downgrade() -> None:
    # Staff-added stories cannot exist without the new columns.
    op.execute(
        "DELETE FROM testimonial_status_events WHERE testimonial_id IN "
        "(SELECT id FROM testimonials WHERE submitter_user_id IS NULL)"
    )
    op.execute("DELETE FROM testimonials WHERE submitter_user_id IS NULL")
    op.drop_constraint("ck_testimonials_submitter_lessons", "testimonials")
    op.drop_constraint("ck_testimonials_author_text", "testimonials")
    op.drop_constraint("ck_testimonials_author", "testimonials")
    op.alter_column("testimonials", "lessons_learned", nullable=False)
    op.alter_column("testimonials", "submitter_user_id", nullable=False)
    op.drop_column("testimonials", "consent_confirmed_at")
    op.drop_column("testimonials", "created_by_user_id")
    op.drop_column("testimonials", "author_role")
    op.drop_column("testimonials", "author_name")
