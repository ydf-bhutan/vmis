"""Consolidate permissions and keep one account role plus volunteer enrollment."""

import sqlalchemy as sa

from alembic import op

revision = "20261120_0113"
down_revision = "20261120_0112"
branch_labels = depends_on = None


# Frozen catalog and role defaults for replaying this revision.
_PERMISSIONS = """\
account.self_service|Accounts & Access|Manage own profile|profile.read profile.update
accounts.view|Accounts & Access|View user accounts|users.read
accounts.manage|Accounts & Access|Create and update user accounts|users.create users.resend_invitation users.send_recovery_link users.update
accounts.status|Accounts & Access|Activate and deactivate accounts|users.activate users.deactivate
accounts.delete|Accounts & Access|Delete user accounts|users.delete
access.view|Accounts & Access|View roles and permissions|permissions.read roles.read
access.manage|Accounts & Access|Manage roles and their permissions|permissions.update roles.create roles.delete roles.update
access.assign|Accounts & Access|Assign roles to accounts|roles.assign
audit.view|Accounts & Access|View audit logs|audit_logs.read
files.own|Accounts & Access|Upload and manage own files|files.delete_own files.upload files.view_own
files.admin|Accounts & Access|View and manage files system-wide|files.manage files.view_all
organizations.view|People & Organizations|View all Organizations / Institutions|organizations.read
organizations.manage|People & Organizations|Manage Organizations / Institutions system-wide|organizations.activate organizations.create organizations.delete organizations.suspend organizations.update
organizations.scoped|People & Organizations|Manage assigned Organizations / Institutions|organizations.read_scoped organizations.update_scoped
organizations.proposals_admin|People & Organizations|Review all Organization / Institution proposals|organizations.requests.read_all organizations.requests.review
organizations.proposals_scoped|People & Organizations|Review assigned Organization / Institution proposals|organizations.requests.approve organizations.requests.read_scoped organizations.requests.reject organizations.requests.request_revision
organizations.members_admin|People & Organizations|Manage all Organization / Institution memberships|organizations.memberships.manage
organizations.members_scoped|People & Organizations|Review memberships in assigned Organizations / Institutions|organizations.memberships.read_scoped organizations.memberships.review
volunteers.view_all|People & Organizations|View all volunteer profiles|volunteers.read_all
volunteers.view_scoped|People & Organizations|View assigned volunteer profiles|volunteers.read_scoped
consent.review_all|People & Organizations|Review guardian consent system-wide|volunteers.consents.admin_override volunteers.consents.read_all
consent.review_scoped|People & Organizations|Review guardian consent in assigned areas|volunteers.consents.read_scoped volunteers.consents.reject volunteers.consents.request_revision volunteers.consents.verify
coordinators.review|People & Organizations|Review coordinator applications|coordinators.applications.approve coordinators.applications.read_all coordinators.applications.reject coordinators.applications.request_revision
coordinators.assignments_view|People & Organizations|View coordinator assignments|coordinators.assignments.read
coordinators.assignments_edit|People & Organizations|Appoint and reassign coordinators|coordinators.assignments.manage
portfolio.review_all|People & Organizations|Review skills and achievements system-wide|portfolio_records.read_all portfolio_records.review_all
portfolio.review_scoped|People & Organizations|Review skills and achievements for assigned volunteers|portfolio_records.read_scoped portfolio_records.review_scoped
events.browse|Events & Reports|Discover events|activities.read
events.participate|Events & Reports|Register for and withdraw from events|hours.read registrations.cancel registrations.create
events.organize|Events & Reports|View, create and edit managed events|events.create events.read events.update
events.release|Events & Reports|Publish managed events|events.publish
events.lifecycle|Events & Reports|Cancel, archive and delete managed events|events.archive events.cancel events.delete
events.review|Events & Reports|Approve event submissions|events.approve
events.administer|Events & Reports|Manage events across all audiences|events.manage_all
events.attendance|Events & Reports|Manage attendance and verify service hours|checkins.record hours.verify registrations.read
reports.view|Events & Reports|View reports|reports.read
certificates.view|Events & Reports|View certificate templates|certificate_templates.read
certificates.manage|Events & Reports|Manage certificate templates|certificate_templates.activate certificate_templates.create certificate_templates.delete
catalogs.view|Settings & Catalogs|View categories and frameworks|badge_rules.read event_types.read focus_areas.read gnh_pillars.read locations.read occupations.read qualifications.read resource_categories.read sdgs.read skills.read volunteer_terms.read
catalogs.manage|Settings & Catalogs|Manage categories and frameworks|achievement_categories.manage badge_rules.create badge_rules.deactivate badge_rules.delete badge_rules.read badge_rules.update event_types.create event_types.deactivate event_types.delete event_types.read event_types.update focus_areas.create focus_areas.deactivate focus_areas.delete focus_areas.read focus_areas.update gnh_pillars.create gnh_pillars.deactivate gnh_pillars.delete gnh_pillars.read gnh_pillars.update occupations.create occupations.deactivate occupations.delete occupations.read occupations.update organizations.types.delete organizations.types.manage qualifications.create qualifications.deactivate qualifications.delete qualifications.read qualifications.update resource_categories.create resource_categories.deactivate resource_categories.delete resource_categories.read resource_categories.update sdgs.create sdgs.deactivate sdgs.delete sdgs.read sdgs.update skills.create skills.deactivate skills.delete skills.read skills.update volunteer_terms.create volunteer_terms.deactivate volunteer_terms.delete volunteer_terms.read volunteer_terms.update
geography.manage|Settings & Catalogs|Manage countries and locations|locations.areas.activate locations.areas.create locations.areas.deactivate locations.areas.delete locations.areas.move locations.areas.update locations.countries.activate locations.countries.create locations.countries.deactivate locations.countries.delete locations.countries.update locations.parent_rules.manage locations.read locations.read_inactive locations.types.activate locations.types.create locations.types.deactivate locations.types.delete locations.types.update
system.configure|Settings & Catalogs|Manage programme and assistant settings|assistant.settings.read assistant.settings.update onboarding.settings.read onboarding.settings.update portfolio_records.settings.read portfolio_records.settings.update
announcements.view|Communication|View managed announcements|announcements.read
announcements.manage|Communication|Create and publish announcements|announcements.archive announcements.create announcements.delete announcements.publish announcements.read announcements.update
resources.view|Communication|View managed resources|resources.read
resources.manage|Communication|Create and maintain resources|resources.archive resources.create resources.read resources.update
testimonials.submit|Communication|Manage own testimonials|testimonials.create_own testimonials.delete_own testimonials.read_own testimonials.withdraw_own
testimonials.moderate|Communication|Review and publish testimonials|testimonials.create_own testimonials.delete_own testimonials.publish testimonials.read_all testimonials.read_own testimonials.reject testimonials.unpublish testimonials.withdraw_own
feedback.participate|Communication|Submit and remove own feedback|feedback.delete_own feedback.submit
communication.manage|Communication|Manage feedback, email and notifications|emails.manage emails.read feedback.delete feedback.delete_own feedback.export feedback.settings.manage feedback.submit feedback.view notifications.manage notifications.send
"""
_ROLES = """\
ADMIN|Administrator|Administers the VMIS platform.|*
CLUSTER_COORDINATOR|Cluster Coordinator|Coordinates assigned Organizations / Institutions.|account.self_service catalogs.view consent.review_scoped events.attendance events.browse events.organize events.participate events.release feedback.participate files.own organizations.members_scoped organizations.scoped portfolio.review_scoped reports.view testimonials.submit volunteers.view_scoped
DZONGKHAG_COORDINATOR|Dzongkhag Coordinator|Coordinates assigned Dzongkhags.|access.assign access.view account.self_service accounts.manage accounts.status accounts.view catalogs.view consent.review_scoped events.attendance events.browse events.organize events.participate events.release feedback.participate files.own organizations.members_scoped organizations.proposals_scoped organizations.scoped portfolio.review_scoped reports.view testimonials.submit volunteers.view_scoped
USER|User|Basic account access and self-service.|account.self_service events.browse events.participate feedback.participate files.own testimonials.submit
"""

PERMISSION_GROUPS = {
    code: (category, name, operations.split())
    for code, category, name, operations in (
        line.split("|") for line in _PERMISSIONS.splitlines()
    )
}
SYSTEM_ROLES = {
    code: (name, description, grants.split())
    for code, name, description, grants in (
        line.split("|") for line in _ROLES.splitlines()
    )
}


def upgrade() -> None:
    connection = op.get_bind()
    op.add_column(
        "users", sa.Column("volunteer_enrolled_at", sa.DateTime(timezone=True))
    )
    op.create_index(
        "ix_users_volunteer_enrollment",
        "users",
        ["id"],
        postgresql_where=sa.text("volunteer_enrolled_at IS NOT NULL"),
    )
    op.execute("""
        UPDATE users u SET volunteer_enrolled_at = ur.assigned_at
        FROM user_roles ur JOIN roles r ON r.id = ur.role_id
        WHERE ur.user_id = u.id AND r.code = 'VOLUNTEER' AND r.is_active
          AND (ur.expires_at IS NULL OR ur.expires_at > CURRENT_TIMESTAMP)
    """)
    connection.execute(
        sa.text("""
            UPDATE roles SET code = 'CUSTOM_' || upper(replace(id::text, '-', ''))
            WHERE code = 'USER' AND NOT is_system_role
        """)
    )
    for code, (name, description, _) in SYSTEM_ROLES.items():
        parameters = {"code": code, "name": name, "description": description}
        connection.execute(
            sa.text("""
                UPDATE roles SET name = left(name, 100) || ' (custom ' || id::text || ')'
                WHERE lower(name) = lower(:name) AND code <> :code
            """),
            parameters,
        )
        connection.execute(
            sa.text("""
                INSERT INTO roles (id, code, name, description, is_system_role, is_active)
                VALUES (gen_random_uuid(), :code, :name, :description, true, true)
                ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name,
                    description = EXCLUDED.description, is_system_role = true, is_active = true
            """),
            parameters,
        )
    op.execute("""
        CREATE TEMP TABLE selected_account_roles ON COMMIT DROP AS
        WITH candidates AS (
            SELECT ur.user_id, r.code, ur.assigned_at, 1 AS priority
            FROM user_roles ur JOIN roles r ON r.id = ur.role_id
            WHERE r.code = 'ADMIN' AND (ur.expires_at IS NULL OR ur.expires_at > CURRENT_TIMESTAMP)
            UNION ALL
            SELECT user_id, 'DZONGKHAG_COORDINATOR', started_at, 2
            FROM administrative_area_coordinator_assignments WHERE is_active
            UNION ALL
            SELECT user_id, 'CLUSTER_COORDINATOR', started_at, 2
            FROM organization_coordinator_assignments WHERE is_active
            UNION ALL
            SELECT ur.user_id, r.code, ur.assigned_at, 3
            FROM user_roles ur JOIN roles r ON r.id = ur.role_id
            WHERE NOT r.is_system_role AND r.code NOT IN ('APPLICANT', 'VOLUNTEER', 'COORDINATOR')
              AND (ur.expires_at IS NULL OR ur.expires_at > CURRENT_TIMESTAMP)
        ), chosen AS (
            SELECT DISTINCT ON (user_id) user_id, code FROM candidates
            ORDER BY user_id, priority, assigned_at DESC, code
        )
        SELECT u.id AS user_id, r.id AS role_id, r.code FROM users u
        LEFT JOIN chosen c ON c.user_id = u.id
        JOIN roles r ON r.code = coalesce(c.code, 'USER')
    """)
    for table, code in (
        ("administrative_area_coordinator_assignments", "DZONGKHAG_COORDINATOR"),
        ("organization_coordinator_assignments", "CLUSTER_COORDINATOR"),
    ):
        connection.execute(
            sa.text(f"""
                UPDATE {table} assignment SET is_active = false,
                    ended_at = greatest(assignment.started_at, CURRENT_TIMESTAMP)
                FROM selected_account_roles chosen
                WHERE assignment.user_id = chosen.user_id
                  AND assignment.is_active AND chosen.code <> :code
            """),
            {"code": code},
        )
    op.execute("""
        DELETE FROM user_roles ur USING selected_account_roles chosen
        WHERE ur.user_id = chosen.user_id AND ur.role_id <> chosen.role_id
    """)
    op.execute("""
        INSERT INTO user_roles (user_id, role_id, granted_by_assignment)
        SELECT user_id, role_id, code IN ('CLUSTER_COORDINATOR', 'DZONGKHAG_COORDINATOR')
        FROM selected_account_roles
        ON CONFLICT (user_id, role_id) DO UPDATE SET
            expires_at = NULL, granted_by_assignment = EXCLUDED.granted_by_assignment
        WHERE EXCLUDED.granted_by_assignment
    """)
    op.create_unique_constraint("uq_user_roles_user_id", "user_roles", ["user_id"])

    # Retain inactive identifiers only where existing content still refers to them.
    op.execute("""
        DELETE FROM roles r WHERE r.code IN ('APPLICANT', 'COORDINATOR')
          AND NOT EXISTS (SELECT 1 FROM announcement_roles a WHERE a.role_id = r.id)
          AND NOT EXISTS (SELECT 1 FROM resource_roles a WHERE a.role_id = r.id)
    """)
    op.execute("""
        UPDATE roles SET is_active = false, is_system_role = false
        WHERE code IN ('APPLICANT', 'VOLUNTEER', 'COORDINATOR')
    """)
    op.execute("""
        INSERT INTO roles (id, code, name, description, is_system_role, is_active)
        VALUES (gen_random_uuid(), 'VOLUNTEER', 'Volunteer audience',
                'Audience for users enrolled in volunteer participation.', false, false)
        ON CONFLICT (code) DO NOTHING
    """)
    _consolidate_permissions(connection)
    _protect_invariants()


def _consolidate_permissions(connection: sa.Connection) -> None:
    # A custom role inherits a group only if it already held every operation in it.
    op.execute("""
        CREATE TEMP TABLE permission_group_operations (
            group_code varchar(150), operation varchar(150)
        ) ON COMMIT DROP
    """)
    connection.execute(
        sa.text(
            "INSERT INTO permission_group_operations VALUES (:group_code, :operation)"
        ),
        [
            {"group_code": code, "operation": operation}
            for code, (_, _, operations) in PERMISSION_GROUPS.items()
            for operation in operations
        ],
    )
    connection.execute(
        sa.text("""
            INSERT INTO permissions (id, code, name, description, category, module, is_active)
            VALUES (gen_random_uuid(), :code, :name, NULL, :category, :module, true)
        """),
        [
            {
                "code": code,
                "name": name,
                "category": category,
                "module": code.split(".")[0],
            }
            for code, (category, name, _) in PERMISSION_GROUPS.items()
        ],
    )
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id
        FROM roles r CROSS JOIN permissions p
        WHERE NOT r.is_system_role AND r.code NOT IN ('APPLICANT', 'VOLUNTEER', 'COORDINATOR')
          AND EXISTS (SELECT 1 FROM permission_group_operations g WHERE g.group_code = p.code)
          AND NOT EXISTS (
            SELECT 1 FROM permission_group_operations g
            WHERE g.group_code = p.code AND NOT EXISTS (
                SELECT 1 FROM role_permissions rp JOIN permissions old ON old.id = rp.permission_id
                WHERE rp.role_id = r.id AND old.code = g.operation AND old.is_active
            )
          )
    """)
    connection.execute(
        sa.text("""
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
            WHERE r.code = :role AND p.code = :permission
        """),
        [
            {"role": role, "permission": permission}
            for role, (_, _, grants) in SYSTEM_ROLES.items()
            for permission in (PERMISSION_GROUPS if grants == ["*"] else grants)
        ],
    )
    op.execute("""
        DELETE FROM permissions p WHERE NOT EXISTS (
            SELECT 1 FROM permission_group_operations g WHERE g.group_code = p.code
        )
    """)


def _protect_invariants() -> None:
    op.execute("""
        CREATE FUNCTION ensure_new_account_role() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF EXISTS (SELECT 1 FROM users WHERE id = NEW.id)
               AND NOT EXISTS (SELECT 1 FROM user_roles WHERE user_id = NEW.id) THEN
                INSERT INTO user_roles (user_id, role_id)
                VALUES (NEW.id, (SELECT id FROM roles WHERE code = 'USER'));
            END IF;
            RETURN NULL;
        END;
        $$;
    """)
    op.execute("""
        CREATE CONSTRAINT TRIGGER ensure_new_account_role
        AFTER INSERT ON users DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION ensure_new_account_role();
    """)
    op.execute("""
        CREATE FUNCTION require_account_role() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF EXISTS (SELECT 1 FROM users WHERE id = OLD.user_id)
               AND NOT EXISTS (SELECT 1 FROM user_roles WHERE user_id = OLD.user_id) THEN
                RAISE EXCEPTION 'Each account requires one role' USING ERRCODE = '23514';
            END IF;
            RETURN NULL;
        END;
        $$;
    """)
    op.execute("""
        CREATE CONSTRAINT TRIGGER require_account_role
        AFTER DELETE OR UPDATE OF user_id ON user_roles DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION require_account_role();
    """)
    op.execute("""
        CREATE FUNCTION protect_system_role() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                IF OLD.is_system_role THEN
                    RAISE EXCEPTION 'System roles cannot be deleted' USING ERRCODE = '23514';
                END IF;
                RETURN OLD;
            END IF;
            IF OLD.is_system_role AND
               (NEW.code, NEW.name, NEW.description, NEW.is_active, NEW.is_system_role, NEW.id)
                  IS DISTINCT FROM
               (OLD.code, OLD.name, OLD.description, OLD.is_active, OLD.is_system_role, OLD.id) THEN
                RAISE EXCEPTION 'System role definitions cannot change' USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$;
    """)
    op.execute("""
        CREATE TRIGGER protect_system_role BEFORE UPDATE OR DELETE ON roles
        FOR EACH ROW EXECUTE FUNCTION protect_system_role();
    """)
    op.execute("""
        CREATE FUNCTION require_assignable_account_role() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF EXISTS (SELECT 1 FROM roles WHERE id = NEW.role_id
                       AND code IN ('APPLICANT', 'VOLUNTEER', 'COORDINATOR')) THEN
                RAISE EXCEPTION 'Legacy audience identifiers cannot be assigned to an account'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$;
    """)
    op.execute("""
        CREATE TRIGGER require_assignable_account_role
        BEFORE INSERT OR UPDATE OF role_id ON user_roles
        FOR EACH ROW EXECUTE FUNCTION require_assignable_account_role();
    """)


def downgrade() -> None:
    raise RuntimeError(
        "The former role assignments and granular permissions cannot be reconstructed. "
        "Restore the database backup taken before this revision to roll back."
    )
