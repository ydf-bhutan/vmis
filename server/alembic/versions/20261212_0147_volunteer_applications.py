"""Restore Volunteer as a system role and require approval for new enrollments."""

import sqlalchemy as sa

from alembic import op

revision = "20261212_0147"
down_revision = "20261201_0146"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "volunteer_applications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "reviewed_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("review_comment", sa.String(2000)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name="ck_volunteer_applications_status",
        ),
        sa.CheckConstraint(
            "(status = 'PENDING') = (reviewed_at IS NULL)",
            name="ck_volunteer_applications_reviewed",
        ),
    )
    op.create_index(
        "uq_volunteer_applications_open",
        "volunteer_applications",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('PENDING', 'APPROVED')"),
    )
    op.create_index(
        "ix_volunteer_applications_queue",
        "volunteer_applications",
        ["status", "submitted_at", "id"],
    )
    op.create_index(
        "ix_volunteer_applications_owner",
        "volunteer_applications",
        ["user_id", "submitted_at", "id"],
    )

    op.execute("""
        UPDATE roles SET name = left(name, 100) || ' (custom ' || id::text || ')'
        WHERE lower(name) = 'volunteer' AND code <> 'VOLUNTEER' AND NOT is_system_role
    """)
    op.execute("""
        INSERT INTO roles (id, code, name, description, is_system_role, is_active)
        VALUES (gen_random_uuid(), 'VOLUNTEER', 'Volunteer',
                'Participates in VMIS as an approved volunteer.', true, true)
        ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name,
          description = EXCLUDED.description, is_system_role = true, is_active = true
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION require_assignable_account_role() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF EXISTS (SELECT 1 FROM roles WHERE id = NEW.role_id
                       AND code IN ('APPLICANT', 'COORDINATOR')) THEN
                RAISE EXCEPTION 'Legacy audience identifiers cannot be assigned to an account'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$;
    """)
    op.execute("""
        INSERT INTO permissions (id, code, name, category, module, is_active)
        VALUES (gen_random_uuid(), 'volunteers.applications_review',
                'Review volunteer applications', 'People & Organizations', 'volunteers', true)
        ON CONFLICT (code) DO NOTHING
    """)
    op.execute("""
        DELETE FROM role_permissions rp USING roles r
        WHERE rp.role_id = r.id AND r.code = 'VOLUNTEER'
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE (r.code = 'ADMIN' AND p.code = 'volunteers.applications_review')
           OR (r.code = 'VOLUNTEER' AND p.code IN (
               'assistant.guidance.use', 'account.self_service', 'files.own',
               'events.browse', 'events.participate', 'testimonials.submit', 'feedback.participate'
           ))
        ON CONFLICT DO NOTHING
    """)
    op.execute("""
        DELETE FROM role_permissions rp USING roles r, permissions p
        WHERE rp.role_id = r.id AND rp.permission_id = p.id AND r.code = 'USER'
          AND p.code IN ('events.participate', 'testimonials.submit')
    """)
    op.execute("""
        INSERT INTO volunteer_applications (
            id, user_id, status, submitted_at, reviewed_at, created_at, updated_at
        )
        SELECT gen_random_uuid(), id, 'APPROVED', volunteer_enrolled_at, volunteer_enrolled_at,
               volunteer_enrolled_at, volunteer_enrolled_at
        FROM users WHERE volunteer_enrolled_at IS NOT NULL AND deleted_at IS NULL
    """)
    op.execute("""
        UPDATE user_roles ur
        SET role_id = volunteer.id, assigned_at = u.volunteer_enrolled_at,
            assigned_by_user_id = NULL, expires_at = NULL, granted_by_assignment = false
        FROM users u, roles basic, roles volunteer
        WHERE ur.user_id = u.id AND ur.role_id = basic.id
          AND basic.code = 'USER' AND volunteer.code = 'VOLUNTEER'
          AND u.volunteer_enrolled_at IS NOT NULL AND u.deleted_at IS NULL
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Restore the pre-migration database backup to roll back volunteer applications "
        "and preserve the former role grants."
    )
