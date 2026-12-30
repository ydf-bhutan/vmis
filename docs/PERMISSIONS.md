# Permission model and implementation review

Source review: 28 October 2026. This is a code and automated-test review, not a penetration test or a production security certification.

## Choosing access for a role

The role editor presents **119 task choices**. Underneath, **182 active atomic permissions** are defined in the source catalog. Existing permission IDs and implemented grants are preserved; a partial selection appears as **Custom access**. Opening an editor or switching between simple and individual modes never expands a role's grants. Explicitly selecting a task grants every action described by that task. Clearing a task removes those actions, including overlapping view rights; the other checkboxes update accordingly.

Descriptions appear beneath every choice. Search covers names, feature names, descriptions and machine codes. Section and search-result selection affects only the displayed actions. Individual-action mode supports unusual read-only or narrowly delegated roles. Approval, deletion, global visibility, scope overrides and access administration remain separate where combining them would cross a security boundary.

The canonical registry is [catalog.json](../server/app/modules/permissions/catalog.json). The permission API supplies friendly names, descriptions, categories, module labels, risk labels and task bundles. These are metadata, not authorization rules. Services continue checking atomic codes from the database, together with current role expiry, ownership, live coordinator assignments and workflow state.

Ten unavailable choices are retired: `activities.create`, `activities.update`, `activities.delete`, `checkins.read`, `hours.read`, `hours.verify`, `reports.read`, `settings.read`, `settings.update`, and `locations.areas.bulk_manage`. No executable API consumes them. Event attendance and event reports keep their implemented event permissions. Account security and personal notifications remain authenticated owner workflows. Retirement disables unsupported rights without deleting their historical role joins.

### Role editor groups (28 December 2026)

This supersedes the counts and editor modes above. The editor lists the assignable permissions in [groups.py](../server/app/modules/permissions/groups.py), which owns their category, name, description and display order (`sort_order` in the API). This metadata takes precedence over `catalog.json` and stored database labels, so relabelling needs no migration. `catalog.json` still describes the underlying operations.

The system-wide permissions for proposals, memberships and guardian consent widen the records a reviewer can reach. Decisions also need the matching assigned-area permission; the descriptions say so.

## API coverage and intentional exceptions

The reviewed [route policy](../server/tests/contracts/permissions/route-policy.json) covers **426 method/path operations**:

| Policy | Operations | Meaning |
| --- | ---: | --- |
| Declared permission plus domain or owner scope | 326 | Route dependencies declare required rights; services still enforce exact record access, ownership and state. |
| Authenticated owner or role workflow | 44 | The current account owns the action; volunteer-only actions additionally check a live role. No arbitrary target account or role can be submitted. |
| Authenticated domain authorization | 19 | File ownership, exact attachment membership, or published content audience determines access. |
| Bearer streams | 2 | Streaming handlers validate their bearer independently and enforce their domain access. |
| Public reference/auth/health routes | 35 | Active public choices, aggregate geography, login/refresh/account creation, password-link redemption, and health. Authentication endpoints retain their origin/token/rate rules. |

Resource and announcement readers can access published records addressed to them without management rights. Their administrative read permissions reveal management history. Private attachment links authorize the exact domain record; they do not give blanket access to someone else's files. Missing/out-of-scope objects may return 404 to avoid disclosing their existence.

The review made coarse permissions explicit on 92 actor-based endpoint functions while retaining the existing service checks. Role creation now requires both `roles.create` and `permissions.update`, matching its ability to assign permissions. Inactive/retired permission IDs are rejected by role writes and excluded from effective grants/catalog choices. API metadata is consistent before and after database backfill.

`GET /api/v1/lookups/roles` requires `roles.assign`, and returns only active roles the person may assign. Coordinators can assign only the basic User role. User forms use public qualification and organization references instead of unrelated catalog administration APIs. `GET /api/v1/events/options` accepts any of `events.read`, `events.create`, `events.update` and returns only active reference IDs/names. Event editing therefore does not require catalog-management rights. Each reference family is bounded to 1,000; larger catalogs return a clear conflict rather than silent truncation.

## Frontend protection

The dashboard shell checks the [route policy](../client/features/permissions/lib/route-access.ts) before mounting private feature children. Direct editor URLs are gated as well as sidebar entries. Unknown sections fail closed, and a coverage test requires every dashboard page to have a policy. Authentication-only pages remain behind the existing AuthGate.

Read-only user readers see account information without mounting edit forms or private edit lookups. User creation/editing checks role-assignment prerequisites; activation and deactivation controls require their respective rights. The client uses the corresponding POST activation endpoint, rather than a combined status API requiring both. Role readers do not call the permission-administration API unless granted access. Role edit/delete/status controls, announcement publishing/uploads, resource archiving/uploads, volunteer registration/withdrawal/feedback and event participant tabs follow their action permissions. Existing domain components retain their permission and workflow checks.

Picker lookups support search and bounded pagination. `GET /api/v1/lookups/users?for=<page>` is the only people list. Each purpose in `users/services/people_options.py` names the permission its page needs and the people it may list; a missing or unknown purpose is refused. It returns IDs and names, never contact details, and its search does not match email. A photo ID is included only for people with `users.read`. `GET /api/v1/lookups/skills` lists active skills for any signed-in person. Staff records carry the names of the people on them, so a page never loads an account to show a name. Public `GET /api/v1/organizations/options` lists active Organizations / Institutions of active types, and `GET /api/v1/admin/organizations/options` accepts the permission of any page that filters by Organization / Institution. Assigned-area permissions list only assigned ones. Both organization lookups return IDs, names, and logo file IDs.

Permission revalidation errors fail closed even when old grants are cached. Role changes invalidate the current identity. Login/logout cancel queries and clear all private query families. Session revision checks prevent delayed refresh responses from restoring an old account or clearing a new identity. Backend checks remain authoritative; frontend gates are presentation controls.

**Issue event certificates directly** (`certificates.issue_events`) is a separate role permission from reviewing event certificate requests. The Administrator system role receives it by default. Direct issuance still requires `events.update` and current access to manage the event. Coordinator requests remain subject to independent review, even if the requester later gains the direct issuance permission.

## Database rollout

[Revision 20261028_0049](../server/alembic/versions/20261028_0049_review_permission_catalog.py) follows 0048. It backfills friendly metadata and disables the ten retired choices. It preserves permission IDs, role joins and any manual deactivation of implemented permissions. Unknown local codes are untouched. It imports no evolving application registry. Its downgrade deliberately retains backward-compatible metadata and disabled unsupported rights, so a rollback never reactivates retired access.

**The migration has not been applied to the development/application database.** Docker's PostgreSQL test service was unavailable during this review. Apply the normal reviewed Alembic upgrade against the intended database after backup and the precautions in [DATABASE.md](DATABASE.md). The application filters retired choices immediately; no broad RBAC seeder is needed for this change.

## Maintaining the contract

1. Add a permission's stable code, friendly action name and precise scope description to the registry and seed defaults. Define a simple task choice if appropriate. Do not combine a scope override, approval or destructive action merely to reduce checkbox count.
2. Protect the API using `require_permission`, `require_actor_permission` or `require_file_permission` (and their any-of actor variants). Enforce ownership, live scope and allowed transitions in the domain service as well. Personal/audience exceptions must be documented rather than accidentally made public.
3. Add database changes with a versioned migration; never rename machine codes or broaden legacy roles implicitly.
4. Add the dashboard route policy and gate page actions with the same API prerequisites. Avoid mounting queries for APIs the user cannot access.
5. Review the route-policy snapshot when adding an operation. Run the contract, denied-request and scope tests. An added route fails the inventory check until reviewed.

Commands from `server/`:

```sh
.venv/Scripts/python.exe -m tests.support.permission_inventory
.venv/Scripts/python.exe -m pytest tests/unit/permissions tests/contracts/permissions -q -p no:cacheprovider
```

Frontend checks from `client/`:

```sh
pnpm typecheck
pnpm exec vitest run --project unit features/permissions
pnpm exec vitest run --project integration tests/integration/auth tests/integration/users tests/integration/events
```

## Validation boundaries

Validation completed on 28 October 2026:

- Full client Vitest suite: **191 passed** across 37 files.
- Backend permission/scope/domain regression run plus migration-graph checks: **1,039 passed**; email/notification unit suites: **25 passed**. These are non-database tests.
- TypeScript, ESLint on changed client files, Ruff on changed Python files, and focused mypy across 31 permission/role/lookup modules: passed.
- Chrome with synthetic API fixtures: partial grants preserved through a role save; denied editor did not mount its catalog requests; 320px layout had no page overflow. Screenshots were visually inspected.
- Two previously stale test expectations were corrected: the standardized 255-character SDG name boundary and registration hook property tracking during refetch. Application registration behavior was unchanged.


The denied-request matrix tests actual mounted HTTP routes with mocked persistence: every private operation rejects anonymous requests, and every declared permission operation rejects an empty grant set. It also rejects role creation when either required right is missing. Existing scope/ownership tests exercise current assignment, out-of-area targets and private-file rules. These tests do not prove live PostgreSQL concurrency, production role configuration, or every possible workflow combination.

Migration data-update behavior is tested against an isolated in-memory SQLite schema, including preservation of IDs, grant joins and manual inactive flags. PostgreSQL migration execution was not available. Frontend tests use synthetic HTTP responses; browser checks likewise intercept API calls rather than touching application records.

## Task choices and underlying rights

| Feature | Choice | Description | Enforced codes |
| --- | --- | --- | --- |
| Badge & milestone rules | Delete badge & milestone rules | Delete unused recognition rule definitions. | `badge_rules.delete` |
| Badge & milestone rules | Manage badge & milestone rules | View, add, edit, activate and deactivate badge & milestone rules. Deletion is separate. | `badge_rules.read`, `badge_rules.create`, `badge_rules.update`, `badge_rules.deactivate` |
| Badge & milestone rules | View badge & milestone rules | View and search badge & milestone rules. | `badge_rules.read` |
| Countries | Delete countries | Delete location countries. | `locations.countries.delete` |
| Countries | Manage countries | Add, edit, activate and deactivate countries. Geography viewing and deletion are separate. | `locations.countries.create`, `locations.countries.update`, `locations.countries.activate`, `locations.countries.deactivate` |
| Event types | Delete event types | Permanently delete unused event types. | `event_types.delete` |
| Event types | Manage event types | View, add, edit, activate and deactivate event types. Deletion is separate. | `event_types.read`, `event_types.create`, `event_types.update`, `event_types.deactivate` |
| Event types | View event types | View and search event types. | `event_types.read` |
| Focus areas | Delete focus areas | Permanently delete unused focus areas. | `focus_areas.delete` |
| Focus areas | Manage focus areas | View, add, edit, activate and deactivate focus areas. Deletion is separate. | `focus_areas.read`, `focus_areas.create`, `focus_areas.update`, `focus_areas.deactivate` |
| Focus areas | View focus areas | View and search focus areas. | `focus_areas.read` |
| GNH pillars | Delete GNH pillars | Permanently delete unused GNH pillars. | `gnh_pillars.delete` |
| GNH pillars | Manage GNH pillars | View, add, edit, activate and deactivate GNH pillars. Deletion is separate. | `gnh_pillars.read`, `gnh_pillars.create`, `gnh_pillars.update`, `gnh_pillars.deactivate` |
| GNH pillars | View GNH pillars | View and search GNH pillars. | `gnh_pillars.read` |
| Geography | View geography | View active countries, location types, and geographic areas in the management workspace. | `locations.read` |
| Geography | View inactive geography | Include inactive countries, location types, and areas in geography results. | `locations.read_inactive` |
| Location hierarchy | Manage location hierarchy | Configure country hierarchy rules. | `locations.parent_rules.manage` |
| Location types | Delete location types | Delete location types. | `locations.types.delete` |
| Location types | Manage location types | Add, edit, activate and deactivate location types. Geography viewing and deletion are separate. | `locations.types.create`, `locations.types.update`, `locations.types.activate`, `locations.types.deactivate` |
| Locations | Delete locations | Delete location areas. | `locations.areas.delete` |
| Locations | Manage locations | Add, edit, activate and deactivate locations. Geography viewing and deletion are separate. | `locations.areas.create`, `locations.areas.update`, `locations.areas.activate`, `locations.areas.deactivate` |
| Locations | Move locations | Move a location within its country hierarchy. | `locations.areas.move` |
| Occupations | Delete occupations | Permanently delete unused occupations. | `occupations.delete` |
| Occupations | Manage occupations | View, add, edit, activate and deactivate occupations. Deletion is separate. | `occupations.read`, `occupations.create`, `occupations.update`, `occupations.deactivate` |
| Occupations | View occupations | View and search occupations. | `occupations.read` |
| Organization types | Delete organization types | Permanently delete unused organization types while preserving referenced records. | `organizations.types.delete` |
| Organization types | Manage organization types | Manage organization type master data. | `organizations.types.manage` |
| Qualifications | Delete qualifications | Permanently delete unused qualification choices. | `qualifications.delete` |
| Qualifications | Manage qualifications | View, add, edit, activate and deactivate qualifications. Deletion is separate. | `qualifications.read`, `qualifications.create`, `qualifications.update`, `qualifications.deactivate` |
| Qualifications | View qualifications | View and search qualifications. | `qualifications.read` |
| Resource categories | Delete resource categories | Delete unused resource categories. | `resource_categories.delete` |
| Resource categories | Manage resource categories | View, add, edit, activate and deactivate resource categories. Deletion is separate. | `resource_categories.read`, `resource_categories.create`, `resource_categories.update`, `resource_categories.deactivate` |
| Resource categories | View resource categories | View and search resource categories. | `resource_categories.read` |
| SDGs | Delete SDGs | Permanently delete unused SDGs. | `sdgs.delete` |
| SDGs | Manage SDGs | View, add, edit, activate and deactivate SDGs. Deletion is separate. | `sdgs.read`, `sdgs.create`, `sdgs.update`, `sdgs.deactivate` |
| SDGs | View SDGs | View and search SDGs. | `sdgs.read` |
| Skills | Delete skills | Permanently delete unused skills. | `skills.delete` |
| Skills | Manage skills | View, add, edit, activate and deactivate skills. Deletion is separate. | `skills.read`, `skills.create`, `skills.update`, `skills.deactivate` |
| Skills | View skills | View and search skills. | `skills.read` |
| Announcements | Manage announcement drafts | View management history and create or edit announcement drafts and attachments. Publishing is separate. | `announcements.read`, `announcements.create`, `announcements.update` |
| Announcements | Publish announcements | Publish, schedule, reschedule, or cancel announcements. | `announcements.publish`, `announcements.archive` |
| Resource Library | Manage library resources | View all library records, create and edit resources, and archive or restore them. | `resources.read`, `resources.create`, `resources.update`, `resources.archive` |
| Testimonials | Moderate testimonials | View submitted testimonials and publish, reject or unpublish them. | `testimonials.read_all`, `testimonials.publish`, `testimonials.reject`, `testimonials.unpublish` |
| Testimonials | Share my experience | View your own testimonial submissions and submit a new one. | `testimonials.read_own`, `testimonials.create_own` |
| Testimonials | Withdraw my testimonials | Withdraw your own testimonials while retaining their history. | `testimonials.withdraw_own` |
| Testimonials | Delete my testimonials | Remove your own testimonials from personal and public views while retaining administrator history. | `testimonials.delete_own` |
| Attendance | Mark participant attendance | Mark participants present or absent within your event-management scope. Volunteer self-service QR attendance is part of personal event participation. | `checkins.record` |
| Event discovery | Browse volunteer events | Discover eligible events, view event details, and use personal saved-event views. Registering requires Participate in events. | `activities.read` |
| Event management | Approve or reject events | Review submitted events and approve or reject them with the required reason. | `events.approve` |
| Event management | Delete event drafts | Delete eligible unsubmitted drafts within your authorized event scope. Published event history is retained. | `events.delete` |
| Event management | Manage event drafts | View events, create and edit drafts, and complete published events within your event scope. | `events.read`, `events.create`, `events.update` |
| Event management | Publish and close events | Submit or publish events, cancel published events, and finalize the records of completed events. Approval remains separate. | `events.publish`, `events.cancel`, `events.archive` |
| Event management | View event settings | View programme-wide event settings, such as automatic record finalization. | `events.settings.read` |
| Event management | Manage event settings | Change programme-wide event settings, such as when completed events are finalized automatically. | `events.settings.update` |
| Event participation | Participate in events | Register for eligible events, withdraw when allowed, and submit feedback after participation. | `registrations.create`, `registrations.cancel` |
| Event participation | View event participants | View event registrations and participant information within the event scope you manage. | `registrations.read` |
| Consent review | Request changes or reject consent submissions | Request corrections or reject consent submissions within your authorized scope. Approval or verification remains separate. | `volunteers.consents.reject`, `volunteers.consents.request_revision` |
| Consent review | Review consent outside assigned scope | Allow authorized administrators to review consent outside their coordinator assignment. Review-action permissions are still required. | `volunteers.consents.admin_override` |
| Consent review | Verify consent submissions | Verify submitted consent within your authorized review scope. | `volunteers.consents.verify` |
| Consent review | View all consent submissions | Read private consent submissions nationally. This does not itself grant review actions. | `volunteers.consents.read_all` |
| Consent review | View assigned consent submissions | Read private consent submissions within your live coordinator scope. | `volunteers.consents.read_scoped` |
| Coordinator applications | Approve coordinator applications | Approve applications and atomically assign role and scope. | `coordinators.applications.approve` |
| Coordinator applications | Request changes or reject coordinator applications | Request corrections or reject coordinator applications within your authorized scope. Approval or verification remains separate. | `coordinators.applications.reject`, `coordinators.applications.request_revision` |
| Coordinator applications | View all coordinator applications | Read coordinator applications. | `coordinators.applications.read_all` |
| Coordinator appointments | Manage coordinator appointments | Manage coordinator assignment lifecycle; manual grants require explicit policy. | `coordinators.assignments.manage` |
| Coordinator appointments | View coordinator appointments | Read current and historical coordinator assignments. | `coordinators.assignments.read` |
| Membership requests | Manage membership requests | Administer affiliation review across organizations. | `organizations.memberships.manage` |
| Membership requests | Review membership requests | Review affiliations within authorized organization scope. | `organizations.memberships.review` |
| Membership requests | View assigned membership requests | Read affiliations within authorized organization scope. | `organizations.memberships.read_scoped` |
| Organization requests | Approve organization requests | Approve organization proposals within authorized scope. | `organizations.requests.approve` |
| Organization requests | Request changes or reject organization requests | Request corrections or reject organization requests within your authorized scope. Approval or verification remains separate. | `organizations.requests.reject`, `organizations.requests.request_revision` |
| Organization requests | Review organization requests nationally | Provide national review authority for organization requests. The specific approval, rejection, or revision permission is still required. | `organizations.requests.review` |
| Organization requests | View all organization requests | Read all organization registration proposals. | `organizations.requests.read_all` |
| Organization requests | View assigned organization requests | Read organization proposals within assigned administrative areas. | `organizations.requests.read_scoped` |
| Organizations | Activate organizations | Activate organizations. | `organizations.activate` |
| Organizations | Add organizations | Create accepted canonical organizations. | `organizations.create` |
| Organizations | Delete organizations | Permanently delete unused organizations while preserving referenced records. | `organizations.delete` |
| Organizations | Edit organizations | Update canonical organization attributes. | `organizations.update` |
| Organizations | Suspend organizations | Suspend an organization while retaining its membership and appointment history. | `organizations.suspend` |
| Organizations | View organizations | Read canonical organizations including inactive lifecycle states. | `organizations.read` |
| Volunteer profiles | View all volunteer profiles | Read safe Volunteer summaries across scopes. | `volunteers.read_all` |
| Volunteer profiles | View assigned volunteer profiles | Read safe Volunteer summaries within coordinator scope. | `volunteers.read_scoped` |
| Audit history | View audit history | Read retained audit history and deletion reasons. | `audit_logs.read` |
| Roles & permissions | Delete custom roles | Delete unused custom roles. Built-in roles and roles assigned to users are protected. | `roles.delete` |
| Roles & permissions | Manage roles and access | Create and edit roles and change the permissions their members receive. This can grant administrative access. | `roles.read`, `roles.create`, `roles.update`, `permissions.read`, `permissions.update` |
| Roles & permissions | View roles and permissions | View roles, assigned permissions, and the available permission catalog. | `roles.read`, `permissions.read` |
| User accounts | Change account availability | Activate and deactivate user accounts. This does not change their assigned role. | `users.activate`, `users.deactivate` |
| User accounts | Delete user accounts | Delete user accounts while preserving history. | `users.delete` |
| User accounts | Manage user accounts | View, invite and edit accounts, including assigning available roles. Area and protected-account restrictions still apply. | `users.read`, `users.create`, `users.update`, `roles.assign` |
| User accounts | Send account access links | Resend invitations and send password-recovery links. No password or token is displayed. | `users.resend_invitation`, `users.send_recovery_link` |
| My profile | View and edit my profile | View and edit your own personal profile. Other accounts are not included. | `profile.read`, `profile.update` |
| Email delivery | Manage email delivery | Retry failed jobs and cancel queued jobs; does not permit arbitrary recipient sending. | `emails.manage` |
| Email delivery | View email delivery | Inspect email delivery metadata and queue statistics; bodies and tokens are excluded. | `emails.read` |
| Private files | Manage private files | Manage upload sessions, purge deleted files and inspect storage health. | `files.manage` |
| Private files | Use my private files | Upload and access your own private files, and remove your unattached temporary files. | `files.upload`, `files.view_own`, `files.delete_own` |
| Private files | View all files | Access any user's private files with an audit event. | `files.view_all` |
| System notifications | Manage system notifications | Inspect notification outbox and channel delivery health. | `notifications.manage` |
| System notifications | Send notifications | Send in-app/email notifications to authorized system users. | `notifications.send` |

Service-hour progress uses `hours.read`; verification uses `hours.verify` plus
live event-management scope. Certificate identity matching is authenticated and
restricted to event managers; public verification only returns allowlisted
certificate details and signature/revocation status.
