"""Replace 70 assignable permissions with 45 and move every role to them.

A role receives a new permission only when it already held everything in it, apart
from the use of a person's own profile, files and feedback. Anything a role would
lose is left for an administrator to decide; see
``python -m app.scripts.role_permission_report``. The previous grants are kept so
that the downgrade is exact.
"""

import sqlalchemy as sa

from alembic import op

revision = "20261230_0178"
down_revision = "20261230_0177"
branch_labels = depends_on = None

# Frozen for replaying this revision: code|category|name|description|operations.
_BEFORE = """\
accounts.view|Accounts|View user accounts|See user accounts and their details. Does not allow editing them.|users.read
accounts.manage|Accounts|Create and update user accounts|Invite users, edit account details, resend invitations and send password recovery links.|users.create users.resend_invitation users.send_recovery_link users.update
accounts.status|Accounts|Activate and deactivate accounts|Allow an account to sign in, or stop it from signing in.|users.activate users.deactivate
accounts.delete|Accounts|Delete user accounts|Remove user accounts while keeping their history.|users.delete
account.self_service|Accounts|Manage own profile|View and update the user's own personal profile only.|profile.read profile.update
access.view|Roles & permissions|View roles and permissions|See roles, the permissions they include and the full permission list.|permissions.read roles.read
access.manage|Roles & permissions|Manage roles and their permissions|Create, edit, activate and delete roles, and choose what each role can do. This can grant any access.|permissions.update roles.create roles.delete roles.update
access.assign|Roles & permissions|Assign roles to accounts|Give an available role to a user account. Does not allow changing the role itself.|roles.assign
organizations.view|Organizations / Institutions|View all Organizations / Institutions|See every Organization / Institution, including suspended ones.|organizations.read
organizations.manage|Organizations / Institutions|Manage Organizations / Institutions system-wide|Add, edit, activate, suspend and delete any Organization / Institution.|organizations.activate organizations.create organizations.delete organizations.suspend organizations.update
organizations.scoped|Organizations / Institutions|Manage assigned Organizations / Institutions|View and edit only the Organizations / Institutions the coordinator is assigned to.|organizations.read_scoped organizations.update_scoped
organizations.proposals_admin|Organizations / Institutions|Review all Organization / Institution proposals|See registration proposals from every area. Also select the assigned proposals permission to approve or reject them.|organizations.requests.read_all organizations.requests.review
organizations.proposals_scoped|Organizations / Institutions|Review assigned Organization / Institution proposals|Approve, reject or return registration proposals from the coordinator's assigned areas.|organizations.requests.approve organizations.requests.read_scoped organizations.requests.reject organizations.requests.request_revision
organizations.members_admin|Organizations / Institutions|Manage all Organization / Institution memberships|See membership requests for all Organizations / Institutions. Also select the assigned memberships permission to approve or reject them.|organizations.memberships.manage
organizations.members_scoped|Organizations / Institutions|Review memberships in assigned Organizations / Institutions|Approve, reject or return membership requests for the coordinator's assigned Organizations / Institutions.|organizations.memberships.read_scoped organizations.memberships.review
volunteers.view_all|Volunteers|View all volunteer profiles|See volunteer profile summaries from every area.|volunteers.read_all
volunteers.view_scoped|Volunteers|View assigned volunteer profiles|See volunteer profile summaries within the coordinator's assignment only.|volunteers.read_scoped
volunteers.applications_review|Volunteers|Review volunteer applications|Approve or reject applications to become a volunteer.|volunteers.applications_review
consent.review_all|Volunteers|Review guardian consent system-wide|See guardian consent forms from every area. Also select the assigned areas permission to verify or reject them.|volunteers.consents.admin_override volunteers.consents.read_all
consent.review_scoped|Volunteers|Review guardian consent in assigned areas|Verify, reject or return guardian consent forms from the coordinator's assigned areas.|volunteers.consents.read_scoped volunteers.consents.reject volunteers.consents.request_revision volunteers.consents.verify
portfolio.review_all|Volunteers|Review skills and achievements system-wide|Review skills and achievements submitted by any volunteer or coordinator, except the user's own.|portfolio_records.read_all portfolio_records.review_all
portfolio.review_scoped|Volunteers|Review skills and achievements for assigned volunteers|Review skills and achievements only from volunteers within the coordinator's assignment.|portfolio_records.read_scoped portfolio_records.review_scoped
coordinators.review|Coordinators|Review coordinator applications|Approve, reject or return coordinator applications. Approval assigns the coordinator role and area.|coordinators.applications.approve coordinators.applications.read_all coordinators.applications.reject coordinators.applications.request_revision
coordinators.assignments_view|Coordinators|View coordinator assignments|See current and past coordinator assignments in every area.|coordinators.assignments.read
coordinators.assignments_view_scoped|Coordinators|View Cluster Coordinators in assigned Dzongkhags|See current Cluster Coordinators only within the coordinator's assigned Dzongkhags.|coordinators.assignments.read_scoped
coordinators.assignments_edit|Coordinators|Appoint and reassign coordinators|Appoint coordinators, change their assigned areas and end their assignments.|coordinators.assignments.manage
events.browse|Events|Discover events|Find events and see their details. Does not include registering.|activities.read
events.participate|Events|Register for and withdraw from events|Register for eligible events, withdraw and see the user's own service hours.|hours.read registrations.cancel registrations.create
events.organize|Events|View, create and edit managed events|Create event drafts and edit events the user manages.|events.create events.read events.update
events.release|Events|Publish managed events|Publish events, or submit them for approval where approval is required.|events.publish
events.lifecycle|Events|Cancel and delete managed events|Cancel published events with a reason and delete drafts that were never submitted.|events.cancel events.delete
events.review|Events|Approve event submissions|Approve or reject events submitted for approval.|events.approve
events.coordinators|Events|Manage event coordinators|Choose which coordinators contribute to events within the user's scope.|events.coordinators
events.attendance|Events|Manage attendance, finalize records and verify service hours|See participants, mark attendance, verify service hours and lock records for completed events.|checkins.record events.archive hours.verify registrations.read
events.administer|Events|Manage events across all audiences|Extend the role's other event permissions to events from every organizer and area.|events.manage_all
reports.view|Reports|View reports|See operational reports, such as event and participation reports.|reports.read
reports.cluster|Reports|Submit cluster programme reports|Prepare and submit reports for the coordinator's assigned cluster.|reports.submit_cluster
reports.district|Reports|Submit Dzongkhag programme reports|Prepare and submit reports for the coordinator's assigned Dzongkhag.|reports.submit_district
reports.district_inbox|Reports|Review and forward cluster programme reports|Read cluster reports sent to an assigned Dzongkhag and forward them to administrators.|reports.forward reports.receive_district
reports.admin_inbox|Reports|View submitted programme reports|Read the programme reports submitted to administrators.|reports.receive_all
reports.routing|Reports|Manage programme report routing|Choose who receives submitted programme reports.|reports.configure_routing
certificates.view|Certificates|View certificate templates|See saved certificate templates.|certificate_templates.read
certificates.manage|Certificates|Manage certificate templates|Create templates, choose the one used for future event certificates and delete unused ones.|certificate_templates.activate certificate_templates.create certificate_templates.delete
certificates.review_events|Certificates|Review event certificate requests|Approve or reject certificate requests for events, and retry failed ones.|certificates.review_events
certificates.issue_events|Certificates|Issue event certificates directly|Issue certificates for completed events the user manages, without requesting approval.|certificates.issue_events
certificates.revoke|Certificates|Revoke issued certificates|Withdraw any issued event or badge certificate with a recorded reason.|certificates.revoke
resources.view|Resources & files|View managed resources|See all Resource Library items, including drafts and archived ones.|resources.read
resources.manage|Resources & files|Create and maintain resources|Add, edit, archive and restore Resource Library items, and choose who can read them.|resources.archive resources.create resources.read resources.update
resources.delete|Resources & files|Delete resources|Remove items from the Resource Library while keeping their audit records.|resources.delete
files.own|Resources & files|Upload and manage own files|Upload files, download them and delete the user's own unused files.|files.delete_own files.upload files.view_own
files.admin|Resources & files|View and manage files system-wide|Open any user's private files, purge deleted files and check storage health.|files.manage files.view_all
announcements.view|Communication|View managed announcements|See announcement history, including drafts and archived announcements.|announcements.read
announcements.manage|Communication|Create and publish announcements|Create, edit, schedule, publish, archive and delete announcements.|announcements.archive announcements.create announcements.delete announcements.publish announcements.read announcements.update
testimonials.submit|Communication|Manage own testimonials|Write, view, withdraw and delete the user's own testimonials.|testimonials.create_own testimonials.delete_own testimonials.read_own testimonials.withdraw_own
testimonials.moderate|Communication|Review and publish testimonials|Add testimonials, publish or reject submissions and remove published ones.|testimonials.create testimonials.create_own testimonials.delete_own testimonials.publish testimonials.read_all testimonials.read_own testimonials.reject testimonials.unpublish testimonials.withdraw_own
feedback.participate|Communication|Submit and remove own feedback|Answer the VMIS feedback form and delete the user's own responses.|feedback.delete_own feedback.submit
communication.manage|Communication|Manage feedback, email and notifications|Read, export and delete feedback, edit the feedback form, send notifications and manage queued emails.|emails.manage emails.read feedback.delete feedback.delete_own feedback.export feedback.settings.manage feedback.submit feedback.view notifications.manage notifications.send
assistant.guidance.use|Vimo assistant|Use Vimo platform guidance|Ask Vimo how to use the parts of VMIS the user can access.|assistant.guidance.use
assistant.personal.use|Vimo assistant|Use Vimo personal assistance|Ask Vimo about the user's own events, service hours, certificates and announcements.|assistant.personal.use
assistant.coordination.use|Vimo assistant|Use Vimo event coordination|Ask Vimo about attendance, feedback and reports for events the user can already manage.|assistant.coordination.use
assistant.reporting.use|Vimo assistant|Use Vimo reporting|Ask Vimo for report figures or a draft overview, within the user's existing report access.|assistant.reporting.use
assistant.actions.use|Vimo assistant|Confirm changes proposed by Vimo|Let Vimo prepare changes, such as event registrations, that run only after the user confirms them.|assistant.actions.use
catalogs.view|Categories & locations|View categories and frameworks|See skills, qualifications, event types, focus areas, SDGs, GNH pillars and other lists used in forms.|badge_rules.read event_types.read focus_areas.read gnh_pillars.read locations.read occupations.read qualifications.read resource_categories.read sdgs.read skills.read
catalogs.manage|Categories & locations|Manage categories and frameworks|Add, edit and remove skills, qualifications, event types, Organization / Institution types and other lists.|achievement_categories.manage badge_rules.create badge_rules.deactivate badge_rules.delete badge_rules.read badge_rules.update event_types.create event_types.deactivate event_types.delete event_types.read event_types.update focus_areas.create focus_areas.deactivate focus_areas.delete focus_areas.read focus_areas.update gnh_pillars.create gnh_pillars.deactivate gnh_pillars.delete gnh_pillars.read gnh_pillars.update occupations.create occupations.deactivate occupations.delete occupations.read occupations.update organizations.types.delete organizations.types.manage qualifications.create qualifications.deactivate qualifications.delete qualifications.read qualifications.update resource_categories.create resource_categories.deactivate resource_categories.delete resource_categories.read resource_categories.update sdgs.create sdgs.deactivate sdgs.delete sdgs.read sdgs.update skills.create skills.deactivate skills.delete skills.read skills.update
geography.manage|Categories & locations|Manage countries and locations|Add, edit and remove countries, Dzongkhags and other locations.|locations.areas.activate locations.areas.create locations.areas.deactivate locations.areas.delete locations.areas.move locations.areas.update locations.countries.activate locations.countries.create locations.countries.deactivate locations.countries.delete locations.countries.update locations.parent_rules.manage locations.read locations.read_inactive locations.types.activate locations.types.create locations.types.deactivate locations.types.delete locations.types.update
system.configure|System & audit logs|Manage programme and assistant settings|Change onboarding, event, skill review and Vimo settings for the whole platform.|assistant.settings.read assistant.settings.update events.settings.read events.settings.update onboarding.settings.read onboarding.settings.update portfolio_records.settings.read portfolio_records.settings.update
email_delivery.manage|System & audit logs|Manage email delivery settings|Change the email server, sender details and sending limits for the whole platform.|email_delivery.manage
audit.view|System & audit logs|View audit logs|See who did what in VMIS, and when.|audit_logs.read
audit_logs.export|System & audit logs|Export audit logs|Download audit records. Also select View audit logs.|audit_logs.export
audit_logs.retention.manage|System & audit logs|Manage audit log retention|Choose how long audit logs are kept and schedule their deletion.|audit_logs.retention.manage
"""
_AFTER = """\
personal.use|Personal use|Use personal features|Manage their own profile and files, browse events and send feedback. Most roles need this.|activities.read feedback.delete_own feedback.submit files.delete_own files.upload files.view_own profile.read profile.update
events.take_part|Personal use|Take part in events|Register for events, see their own service hours and write testimonials.|activities.read hours.read registrations.cancel registrations.create testimonials.create_own testimonials.delete_own testimonials.read_own testimonials.withdraw_own
vimo.use|Personal use|Use Vimo|Ask Vimo for help, and confirm changes it prepares for them.|assistant.actions.use assistant.guidance.use assistant.personal.use
vimo.staff|Personal use|Use Vimo for staff work|Ask Vimo about events and reports they can already open.|assistant.coordination.use assistant.reporting.use
accounts.view|Users and roles|View user accounts|See accounts and their details. Coordinators see only people in their assigned areas.|users.read
accounts.administer|Users and roles|Manage user accounts|Invite, edit, activate and deactivate accounts, and choose their role. They cannot give anyone more access than they have.|permissions.read roles.assign roles.read users.activate users.create users.deactivate users.read users.resend_invitation users.send_recovery_link users.update
accounts.remove|Users and roles|Delete user accounts|View accounts and remove them while keeping their history.|users.delete users.read
access.administer|Users and roles|Manage roles and permissions|Create roles and choose what each role can do, within their own access.|permissions.read permissions.update roles.create roles.delete roles.read roles.update
organizations.view|Organizations / Institutions|View all Organizations / Institutions|See every Organization / Institution, including suspended ones.|organizations.read
organizations.manage_all|Organizations / Institutions|Manage all Organizations / Institutions|Add, edit, suspend and delete any Organization / Institution, and review its members.|organizations.activate organizations.create organizations.delete organizations.memberships.manage organizations.memberships.read_scoped organizations.memberships.review organizations.read organizations.suspend organizations.update
organizations.manage_assigned|Organizations / Institutions|Manage assigned Organizations / Institutions|Edit the Organizations / Institutions they are assigned to, and review their members.|organizations.memberships.read_scoped organizations.memberships.review organizations.read_scoped organizations.update_scoped
organizations.requests_all|Organizations / Institutions|Review all new Organization / Institution requests|Approve, reject or return requests from every area.|organizations.requests.approve organizations.requests.read_all organizations.requests.reject organizations.requests.request_revision organizations.requests.review
organizations.requests_assigned|Organizations / Institutions|Review assigned Organization / Institution requests|Approve, reject or return requests from their assigned areas.|organizations.requests.approve organizations.requests.read_scoped organizations.requests.reject organizations.requests.request_revision
volunteers.view_all|Volunteers|View all volunteers|See volunteer profiles from every area.|volunteers.read_all
volunteers.view_scoped|Volunteers|View assigned volunteers|See volunteer profiles from their assigned areas.|volunteers.read_scoped
volunteers.applications_review|Volunteers|Review volunteer applications|Approve or reject people who apply to volunteer.|volunteers.applications_review
consent.manage_all|Volunteers|Review all guardian consent forms|Check, approve, reject or return consent forms from every area.|volunteers.consents.admin_override volunteers.consents.read_all volunteers.consents.reject volunteers.consents.request_revision volunteers.consents.verify
consent.review_scoped|Volunteers|Review assigned guardian consent forms|Check, approve, reject or return consent forms from their assigned areas.|volunteers.consents.read_scoped volunteers.consents.reject volunteers.consents.request_revision volunteers.consents.verify
portfolio.review_all|Volunteers|Review all skills and achievements|Approve or return entries from anyone except themselves.|portfolio_records.read_all portfolio_records.review_all
portfolio.review_scoped|Volunteers|Review assigned skills and achievements|Approve or return entries from their assigned volunteers.|portfolio_records.read_scoped portfolio_records.review_scoped
coordinators.assignments_view|Coordinators|View all coordinators|See current and past coordinators in every area.|coordinators.assignments.read
coordinators.assignments_view_scoped|Coordinators|View assigned Cluster Coordinators|See Cluster Coordinators in their assigned Dzongkhags.|coordinators.assignments.read_scoped
coordinators.administer|Coordinators|Manage coordinators|Review applications, appoint coordinators, change their areas and end their assignments.|coordinators.applications.approve coordinators.applications.read_all coordinators.applications.reject coordinators.applications.request_revision coordinators.assignments.manage coordinators.assignments.read
events.view|Events|View events|See the events they help manage, without changing them.|events.read
events.run|Events|Create and run events|Create, edit and publish events, mark attendance and confirm service hours.|checkins.record events.archive events.create events.publish events.read events.update files.delete_own files.upload files.view_own hours.verify registrations.read
events.withdraw|Events|Cancel and delete events|Cancel published events and delete drafts.|events.cancel events.delete events.read
events.approvals|Events|Approve events|Approve or reject events sent for approval.|events.approve events.read
events.choose_coordinators|Events|Choose event coordinators|Choose which coordinators help with an event.|events.coordinators events.read
events.all_areas|Events|Work with events from all areas|See events from every area, and use their other event permissions on them.|events.manage_all events.read
certificates.templates|Certificates|Manage certificate templates|Create templates and choose which one is used.|certificate_templates.activate certificate_templates.create certificate_templates.delete certificate_templates.read
certificates.approvals|Certificates|Approve and revoke certificates|Approve or reject requests, and withdraw certificates. People who also run events can issue theirs without a request.|certificates.issue_events certificates.review_events certificates.revoke
reports.view|Reports|View reports|See reports for the areas they coordinate. Other roles must also be able to view all volunteers and work with events from all areas.|reports.read
reports.prepare|Reports|Submit coordinator reports|Prepare reports for their assignment and forward them. Works only for coordinators.|reports.forward reports.receive_district reports.submit_cluster reports.submit_district
reports.administer|Reports|Manage submitted reports|Read submitted reports and choose who receives them. Works only for Administrators.|reports.configure_routing reports.receive_all
resources.administer|Content|Manage resources|Add, edit, archive and delete Resource Library items, and choose who can read them.|files.delete_own files.upload files.view_own resources.archive resources.create resources.delete resources.read resources.update
announcements.administer|Content|Manage announcements|Write, schedule, publish and delete announcements.|announcements.archive announcements.create announcements.delete announcements.publish announcements.read announcements.update files.delete_own files.upload files.view_own
testimonials.moderate|Content|Manage testimonials|Add testimonials, and publish, reject or remove them.|testimonials.create testimonials.create_own testimonials.delete_own testimonials.publish testimonials.read_all testimonials.read_own testimonials.reject testimonials.unpublish testimonials.withdraw_own
feedback.administer|Content|Manage feedback|Read, export and delete feedback, and edit the feedback form.|feedback.delete feedback.delete_own feedback.export feedback.settings.manage feedback.submit feedback.view
catalogs.view|Lists and locations|View lists and locations|See the skills, event types, locations and other lists used in forms.|badge_rules.read event_types.read focus_areas.read gnh_pillars.read locations.read occupations.read qualifications.read resource_categories.read sdgs.read skills.read
catalogs.administer|Lists and locations|Manage lists and locations|Add, edit and remove items in those lists.|achievement_categories.manage badge_rules.create badge_rules.deactivate badge_rules.delete badge_rules.read badge_rules.update event_types.create event_types.deactivate event_types.delete event_types.read event_types.update files.delete_own files.upload files.view_own focus_areas.create focus_areas.deactivate focus_areas.delete focus_areas.read focus_areas.update gnh_pillars.create gnh_pillars.deactivate gnh_pillars.delete gnh_pillars.read gnh_pillars.update locations.areas.activate locations.areas.create locations.areas.deactivate locations.areas.delete locations.areas.move locations.areas.update locations.countries.activate locations.countries.create locations.countries.deactivate locations.countries.delete locations.countries.update locations.parent_rules.manage locations.read locations.read_inactive locations.types.activate locations.types.create locations.types.deactivate locations.types.delete locations.types.update occupations.create occupations.deactivate occupations.delete occupations.read occupations.update organizations.types.delete organizations.types.manage qualifications.create qualifications.deactivate qualifications.delete qualifications.read qualifications.update resource_categories.create resource_categories.deactivate resource_categories.delete resource_categories.read resource_categories.update sdgs.create sdgs.deactivate sdgs.delete sdgs.read sdgs.update skills.create skills.deactivate skills.delete skills.read skills.update
system.configure|System|Change programme settings|Change onboarding, event, skill review and Vimo settings for the whole platform.|assistant.settings.read assistant.settings.update events.settings.read events.settings.update onboarding.settings.read onboarding.settings.update portfolio_records.settings.read portfolio_records.settings.update
communication.administer|System|Manage email and notifications|Change email settings, retry failed emails and send notifications.|email_delivery.manage emails.manage emails.read notifications.manage notifications.send
files.admin|System|Open all private files|Open anyone's private files and remove deleted ones.|files.manage files.view_all
audit.review|System|View audit logs|See and download the record of who did what.|audit_logs.export audit_logs.read
audit_logs.retention.manage|System|Manage audit log storage|Choose how long audit logs are kept before they are deleted.|audit_logs.retention.manage
"""


def _parse(table: str) -> dict[str, tuple[str, str, str, frozenset[str]]]:
    rows = (line.split("|") for line in table.splitlines())
    return {
        code: (category, name, description, frozenset(operations.split()))
        for code, category, name, description, operations in rows
    }


BEFORE = _parse(_BEFORE)
AFTER = _parse(_AFTER)
PERSONAL = AFTER["personal.use"][3]
PERSONAL_BEFORE = {
    "account.self_service",
    "files.own",
    "feedback.participate",
    "events.browse",
}
COORDINATORS = {"CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"}


def operations(codes, table) -> frozenset[str]:
    return frozenset().union(*(table[code][3] for code in codes if code in table))


def convert(role_code: str, codes: set[str]) -> set[str]:
    """The new permissions for a role that holds these old ones."""
    held = operations(codes, BEFORE) | PERSONAL
    if role_code in COORDINATORS and codes & {"reports.cluster", "reports.district"}:
        # The two coordinator roles share one report permission. The server still
        # allows each of them only its own report steps.
        held |= AFTER["reports.prepare"][3]
    converted = {
        code
        for code, item in AFTER.items()
        if code != "personal.use" and item[3] <= held
    }
    if codes & PERSONAL_BEFORE:
        converted.add("personal.use")
    return converted


def restore(codes: set[str]) -> set[str]:
    """The old permissions fully covered by these new ones."""
    held = operations(codes, AFTER)
    return {code for code, item in BEFORE.items() if item[3] <= held}


def _grants(connection: sa.Connection, table: str) -> dict:
    source = {
        "role_permissions": """
            SELECT r.id, r.code, p.code FROM roles r
            LEFT JOIN role_permissions rp ON rp.role_id = r.id
            LEFT JOIN permissions p ON p.id = rp.permission_id AND p.is_active
        """,
        "role_permission_backups": """
            SELECT r.id, r.code, b.permission_code FROM roles r
            JOIN role_permission_backups b ON b.role_id = r.id
        """,
    }[table]
    roles: dict = {}
    for role_id, role_code, code in connection.execute(sa.text(source)):
        granted = roles.setdefault(role_id, (role_code, set()))[1]
        if code:
            granted.add(code)
    return roles


def _replace(connection: sa.Connection, old: dict, new: dict, grants: dict) -> None:
    parameters = [
        {
            "code": code,
            "category": category,
            "name": name,
            "description": description,
            "module": code.partition(".")[0],
        }
        for code, (category, name, description, _) in new.items()
    ]
    connection.execute(
        sa.text("""
            INSERT INTO permissions (id, code, name, description, category, module, is_active)
            VALUES (gen_random_uuid(), :code, :name, :description, :category, :module, true)
            ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name,
                description = EXCLUDED.description, category = EXCLUDED.category,
                is_active = true
        """),
        parameters,
    )
    op.execute("DELETE FROM role_permissions")
    connection.execute(
        sa.text("DELETE FROM permissions WHERE code IN :codes").bindparams(
            sa.bindparam("codes", sorted(old.keys() - new.keys()), expanding=True)
        )
    )
    rows = [
        {"role_id": role_id, "code": code}
        for role_id, codes in grants.items()
        for code in sorted(codes)
    ]
    if rows:
        connection.execute(
            sa.text("""
                INSERT INTO role_permissions (role_id, permission_id)
                SELECT :role_id, id FROM permissions WHERE code = :code
            """).bindparams(sa.bindparam("role_id", type_=sa.Uuid())),
            rows,
        )


def upgrade() -> None:
    connection = op.get_bind()
    # Role edits wait until the move is finished, so none are lost.
    op.execute("LOCK TABLE roles, permissions, role_permissions IN EXCLUSIVE MODE")
    backups = op.create_table(
        "role_permission_backups",
        sa.Column(
            "role_id",
            sa.Uuid(),
            sa.ForeignKey("roles.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("permission_code", sa.String(150), primary_key=True),
    )
    roles = _grants(connection, "role_permissions")
    rows = [
        {"role_id": role_id, "permission_code": code}
        for role_id, (_, codes) in roles.items()
        for code in sorted(codes & BEFORE.keys())
    ]
    if rows:
        op.bulk_insert(backups, rows)
    _replace(
        connection,
        BEFORE,
        AFTER,
        {role_id: convert(code, held) for role_id, (code, held) in roles.items()},
    )


def downgrade() -> None:
    connection = op.get_bind()
    op.execute("LOCK TABLE roles, permissions, role_permissions IN EXCLUSIVE MODE")
    previous = _grants(connection, "role_permission_backups")
    grants = {}
    for role_id, (code, held) in _grants(connection, "role_permissions").items():
        before = previous.get(role_id, (code, set()))[1]
        # A role edited since the upgrade keeps that decision.
        unchanged = held & AFTER.keys() == convert(code, before)
        grants[role_id] = before if unchanged else restore(held)
    _replace(connection, AFTER, BEFORE, grants)
    op.drop_table("role_permission_backups")
