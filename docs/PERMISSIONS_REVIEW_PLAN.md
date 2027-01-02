# Permissions: review, simplification and testing plan

This file tracks two pieces of work: making permissions simpler for non-technical administrators, and proving that each one allows exactly what it says. Update it in the same change as the code.

**Last updated:** 30 December 2026
**Now:** steps 1 to 5 are built. From step 3, only 3.7, the test with two non-technical people, is left.
**Next:** step 6, which needs you.

| Step | Work | Status |
| --- | --- | --- |
| 0 | Review the current permissions and write this plan | **Done** |
| 1 | Build the automatic permission check and record today's results | **Done** |
| 2 | Fix the problems found (F1–F15, and anything step 1 finds) | **Done** |
| 3 | Simplify: 70 permissions become 45, with clearer names | **Done**, except 3.7 (**Needs you**) |
| 4 | Check each module in depth (M1–M10) | **Done** |
| 5 | Check the screens in a real browser, role by role | **Done** |
| 6 | Release checks on the test server | Needs you |

**Status words.** *Done*: built, tested and documented. *To do*: not started. *Decide*: waiting for a decision. *Needs you*: needs an account, a server or a person outside the code.

## The goal

For every permission:

1. **With it**, the person sees the feature and can finish the task.
2. **Without it**, the menu item, page and buttons are hidden, and the server refuses the request even if someone types the address or calls the API directly.
3. **Nothing extra** comes with it.
4. An administrator can tell what it does from its name and description alone.

The server decides access. Hiding a button is only for convenience, so every check covers both.

## What exists today

| | Count |
| --- | --- |
| Permissions an administrator can tick | 70, in 13 sections |
| Detailed actions behind them (for example `users.create`) | 204 in use, 8 retired |
| API operations | 589, of which 415 declare a permission on the route |
| Built-in roles | 5: Administrator, Cluster Coordinator, Dzongkhag Coordinator, User, Volunteer |

**Already good**

- Administrators never see the 204 detailed actions. Every one belongs to at least one of the 70 permissions.
- The API has no unknown or retired permission on any route.
- A person cannot create or assign a role with more access than they have. Only an Administrator can assign the Administrator role.
- Pages without an access rule are blocked by default.
- Tests already prove that every private operation refuses signed-out people, and that each of the 415 refuses a person with no permissions (1,063 permission tests pass).

**Proven by step 1**

- All 415 operations refuse a person who has every permission *except* the needed one, and accept a person with only the needed one.
- An account with no permissions reaches only its own records and published content.
- No menu item leads to a page that its own permission cannot open.

**Not proven yet**

- That a person can finish a whole task on the screen (step 5).
- That areas, ownership and record status are respected in every module (step 4).

## Problems found while reading the code

F1 to F6 and F13 are confirmed by tests. F7 to F12, F14 and F15 come from reading the code. Each one gets a test before it is fixed.

| # | Problem | Effect | Suggested fix | Status |
| --- | --- | --- | --- | --- |
| F1 | Some permissions do nothing alone. "Create and update user accounts" also needs "Assign roles to accounts" and "View user accounts". "Manage Organizations / Institutions" needs the view permission. "Manage all memberships" needs the assigned one before its page opens. | An administrator ticks a box and the person still cannot do the task. | Each permission includes everything it needs (step 3). | **Done** |
| F2 | "Approve event submissions" cannot open an event without "View, create and edit managed events". | A person who should only approve must also be able to create and edit. | Add view access to the approve permission. | **Done** |
| F3 | Report permissions also check the role itself. A custom role with "View reports" is refused with "An active reporting role is required". Submitting, forwarding and receiving reports work the same way. | Report permissions do nothing for custom roles. | Custom roles can view programme activity when they can also view all volunteers and all events. Nothing else about reports opens for them. | **Done** |
| F4 | The area limit on user accounts applies only to Dzongkhag Coordinators. Anyone else given "View user accounts", such as a Cluster Coordinator, sees every account. | Possible exposure of personal details. | Cluster Coordinators see and manage only members of their assigned Organizations / Institutions. The limit stays while a coordinator is waiting for clearance. | **Done** |
| F5 | The role list for new accounts includes roles the person is not allowed to assign, such as Administrator. The server refuses the choice when saving. | A confusing error, not a leak. | List only the roles they can assign. | **Done** |
| F6 | No server check was found that stops an Administrator from removing "Manage roles and their permissions" from the Administrator role. | Everyone could be locked out of role management. A recovery script exists, but it needs server access. | Refuse that change with a clear message. | **Done** |
| F7 | "Manage feedback, email and notifications" covers three unrelated jobs, and a separate permission covers email settings. | A person who should only read feedback can also send notifications. | Split feedback from email (step 3). | **Done** |
| F8 | The [permission guide](PERMISSIONS.md) still says 119 choices, 182 actions and 426 operations. | Misleading guide. | Rewrite it in step 3. | **Done** |
| F9 | Some filters and dropdowns disappear without an unrelated permission. This affects coordinator applications, coordinators, volunteers, shortlists, guardian consent, memberships and Organization / Institution requests. | The page opens, but the person cannot filter it or finish the task. | Use the [shared name lists](#filters-dropdowns-and-names), allowed by the page's own permission. | **Done** |
| F10 | The audit log filter asks for an "Actor ID" and a "Target ID", which must be typed in full. | Nobody can use it without copying a long technical code. | Replace "Actor ID" with a person search that shows names, and stop asking for a target ID. | **Done** |
| F11 | Pages that show who applied, reviewed or appointed someone load the full account to get the name. Without "View user accounts", they show "Account details are restricted". | A person can review a coordinator application without seeing who applied. | Send the person's name with the record. | **Done** |
| F12 | No screen uses these five lookup APIs: `/lookups/organizations`, `/countries`, `/dzongkhags`, `/gewogs` and `/chiwogs`. Other APIs already return the same lists. | Duplicate code to protect and test. | Confirm nothing outside the project uses them, then remove them. | **Done** |
| F13 | "Manage attendance, finalize records and verify service hours" cannot open the participant list without "View, create and edit managed events". | A person given only attendance cannot mark it. | Include view access in the permission. | **Done** |
| F14 | Review pages show a document's file name, type and size only with "View and manage files system-wide". Opening the document works. | Reviewers do not see what they are about to open. | Send these details with the record. | **Done** |
| F15 | 16 permissions open no page unless another permission is also given. | An administrator can tick a box that does nothing. | Each permission includes what it needs (step 3). | **Done** |
| F16 | Filtering volunteers by skill still needed "View lists and locations", although the filter itself loaded. | The page showed an error after choosing a skill. | The page's own permission is enough. | **Done** |
| F17 | Total service hours in the volunteer and coordinator lists appear only for people who also have "Take part in events". | Two unrelated permissions together show more than each says. | Whoever can view the list sees its hours. A new detailed action, `hours.read_others`, comes with the four view permissions and "Manage coordinators". | **Done** |
| F18 | A person could approve their own event, reject or approve their own Organization / Institution request, and mark their own attendance or confirm their own service hours. | Someone could approve their own work or credit themselves hours. | The server refuses, and asks for another reviewer. People who may publish events directly are not affected for events. | **Done** |
| F19 | Applicants who are also reviewers were emailed to review their own Organization / Institution request or coordinator application. | They were asked to do something the server refuses. | They no longer receive it. | **Done** |
| F20 | Submitting an event, or giving feedback on it, replied with the event's state before checking access. | Someone who already had an event's ID could learn that a hidden event exists and its state. | Access is checked first. | **Done** |
| F21 | The menu showed "Feedback" to people who may neither send nor manage it. | The link opened a page saying they have no access. | The link and the page follow the same rule. | **Done** |
| F22 | "My coordinator applications" was offered without "Use personal features". | The page showed an error, because applying needs the person's profile. | It appears only with that permission. An application already sent can still be opened. | **Done** |
| F23 | Vimo was offered, and answered general questions, without "Use Vimo". | The permission did not control what its name says, and used up the paid model. | The server refuses before contacting the model, and the menu link and the "Ask Vimo" button are hidden. | **Done** |
| F24 | Dzongkhag Coordinators saw "Organization / Institution Requests" while area review is switched off, which is the default. | The page and the dashboard asked for records the server refuses. | It appears only while the setting is on. | **Done** |
| F25 | Older report pages opened for roles that cannot use them, and Vimo sent Dzongkhag Coordinators to the wrong one. | An empty page with a refused request. | Each page follows the role rule of the server, and Vimo's link is corrected. | **Done** |
| F26 | A person who only approves events saw "Could not load this event" after approving from the event's page. | A successful approval looked like a failure. | They return to the event list. | **Done** |
| F27 | The on/off switch in Resource Categories could be used with view access only. | The change was refused after clicking. | The switch only shows the status, as on the other list pages. | **Done** |

New problems get the next F number. A confirmed leak is fixed before any other work.

## Are the permissions right?

**Too detailed in places.** The system has five permissions for certificates, six for reports and five for Vimo. Most are given only to Administrators, so splitting them adds work without adding control.

**Too broad in one place.** See F7.

**Names are mostly clear, but some descriptions depend on other boxes.** "Also select the assigned proposals permission to approve or reject them" is hard for a non-technical person. After step 3, no permission needs a second one.

### Rules for the new list

1. One permission is one job a person could be given, not one button.
2. Managing something always includes viewing it.
3. Names start with an action: *View*, *Manage*, *Review*, *Approve*, *Delete*.
4. Descriptions are one or two short sentences, with no technical words.
5. *All* means every area. *Assigned* means only the coordinator's own Organizations / Institutions or Dzongkhags.
6. A permission stays separate when it gives access to private data, crosses areas, approves someone else's work, or can give access to others.

### Proposed list: 45 permissions

"Replaces" lists the current codes, and is also the checklist of all 70. ★ marks sensitive access, which the role editor should label.

| # | New name | What it lets a person do | Replaces | Module |
| --- | --- | --- | --- | --- |
| | **Personal use** | | | |
| 1 | Use personal features | Manage their own profile and files, browse events and send feedback. | `account.self_service` `files.own` `feedback.participate` `events.browse` | M1 |
| 2 | Take part in events | Register for events, see their service hours and write testimonials. | `events.participate` `testimonials.submit` | M1 |
| 3 | Use Vimo | Ask Vimo for help, and confirm changes it prepares for them. | `assistant.guidance.use` `assistant.personal.use` `assistant.actions.use` | M10 |
| 4 | Use Vimo for staff work | Ask Vimo about events and reports they can already open. | `assistant.coordination.use` `assistant.reporting.use` | M10 |
| | **Users and roles** | | | |
| 5 | View user accounts | See accounts and their details. | `accounts.view` | M2 |
| 6 | Manage user accounts ★ | Invite, edit, activate and deactivate accounts, and choose their role. | `accounts.manage` `accounts.status` `access.assign` `access.view` | M2 |
| 7 | Delete user accounts ★ | Remove accounts while keeping their history. | `accounts.delete` | M2 |
| 8 | Manage roles and permissions ★ | Create roles and choose what each role can do. | `access.manage` | M2 |
| | **Organizations / Institutions** | | | |
| 9 | View all Organizations / Institutions | See every Organization / Institution, including suspended ones. | `organizations.view` | M3 |
| 10 | Manage all Organizations / Institutions | Add, edit, suspend and delete them, and review their members. | `organizations.manage` `organizations.members_admin` | M3 |
| 11 | Manage assigned Organizations / Institutions | Edit the ones they are assigned to, and review their members. | `organizations.scoped` `organizations.members_scoped` | M3 |
| 12 | Review all new Organization / Institution requests | Approve, reject or return requests from every area. | `organizations.proposals_admin` | M3 |
| 13 | Review assigned Organization / Institution requests | Approve, reject or return requests from their assigned areas, while area review is on in Onboarding settings. | `organizations.proposals_scoped` | M3 |
| | **Volunteers** | | | |
| 14 | View all volunteers | See volunteer profiles from every area. | `volunteers.view_all` | M4 |
| 15 | View assigned volunteers | See volunteer profiles from their assignment. | `volunteers.view_scoped` | M4 |
| 16 | Review volunteer applications | Approve or reject people who apply to volunteer. | `volunteers.applications_review` | M4 |
| 17 | Review all guardian consent forms ★ | Check consent forms from every area. | `consent.review_all` | M4 |
| 18 | Review assigned guardian consent forms ★ | Check consent forms from their assigned areas. | `consent.review_scoped` | M4 |
| 19 | Review all skills and achievements | Approve or return entries from anyone except themselves. | `portfolio.review_all` | M4 |
| 20 | Review assigned skills and achievements | Approve or return entries from their assigned volunteers. | `portfolio.review_scoped` | M4 |
| | **Coordinators** | | | |
| 21 | View all coordinators | See current and past coordinators in every area. | `coordinators.assignments_view` | M5 |
| 22 | View assigned Cluster Coordinators | See Cluster Coordinators in their assigned Dzongkhags. | `coordinators.assignments_view_scoped` | M5 |
| 23 | Manage coordinators ★ | Review applications, appoint coordinators, change their areas and end their assignments. | `coordinators.review` `coordinators.assignments_edit` | M5 |
| | **Events** | | | |
| 24 | View events | See managed events without changing them. | New: view part of `events.organize` | M6 |
| 25 | Create and run events | Create, edit and publish events, mark attendance and confirm service hours. | `events.organize` `events.release` `events.attendance` | M6 |
| 26 | Cancel and delete events | Cancel published events and delete drafts. | `events.lifecycle` | M6 |
| 27 | Approve events | Approve or reject events sent for approval. | `events.review` | M6 |
| 28 | Choose event coordinators | Choose which coordinators help with an event. | `events.coordinators` | M6 |
| 29 | Work with events from all areas ★ | Use their other event permissions on every event. | `events.administer` | M6 |
| | **Certificates** | | | |
| 30 | Manage certificate templates | Create templates and choose which one is used. | `certificates.view` `certificates.manage` | M7 |
| 31 | Approve and revoke certificates | Approve requests, issue certificates and withdraw them. | `certificates.review_events` `certificates.issue_events` `certificates.revoke` | M7 |
| | **Reports** | | | |
| 32 | View reports | See reports and figures for the areas they can access. | `reports.view` | M7 |
| 33 | Submit coordinator reports | Prepare reports for their assignment and forward them. | `reports.cluster` `reports.district` `reports.district_inbox` | M7 |
| 34 | Manage submitted reports | Read submitted reports and choose who receives them. | `reports.admin_inbox` `reports.routing` | M7 |
| | **Content** | | | |
| 35 | Manage resources | Add, edit, archive and delete Resource Library items. | `resources.view` `resources.manage` `resources.delete` | M8 |
| 36 | Manage announcements | Write, schedule, publish and delete announcements. | `announcements.view` `announcements.manage` | M8 |
| 37 | Manage testimonials | Add testimonials, and publish, reject or remove them. | `testimonials.moderate` | M8 |
| 38 | Manage feedback | Read, export and delete feedback, and edit the form. | Feedback part of `communication.manage` | M8 |
| | **Lists and locations** | | | |
| 39 | View lists and locations | See the skills, event types, locations and other lists used in forms. | `catalogs.view` | M9 |
| 40 | Manage lists and locations | Add, edit and remove items in those lists. | `catalogs.manage` `geography.manage` | M9 |
| | **System** | | | |
| 41 | Change programme settings ★ | Change onboarding, event, skill review and Vimo settings. | `system.configure` | M10 |
| 42 | Manage email and notifications ★ | Change email settings, retry failed emails and send notifications. | `email_delivery.manage`, email part of `communication.manage` | M10 |
| 43 | Open all private files ★ | Open anyone's private files and remove deleted ones. | `files.admin` | M10 |
| 44 | View audit logs ★ | See and download the record of who did what. | `audit.view` `audit_logs.export` | M10 |
| 45 | Manage audit log storage ★ | Choose how long audit logs are kept. | `audit_logs.retention.manage` | M10 |

The 204 detailed actions stay in the code, so the checks on each route do not need rewriting. Only the grouping, names and descriptions change.

**Effect on the built-in roles:** each keeps the access it has now. The one technical exception is number 33: each coordinator role also receives the other one's report actions, which the server still refuses without the matching role. Step 3 must confirm this by comparing each role before and after.

## Filters, dropdowns and names

A person who can open a page must be able to use everything on it without extra permissions. For example, someone who can view audit logs can filter them by person, without being able to open user accounts. This applies to every feature, not only users.

### One shared API for each kind of list

Features reuse these. A new page adds an entry to an existing list, not a new API.

| Kind of list | Shared API | Who can load it | What it returns |
| --- | --- | --- | --- |
| People | `GET /api/v1/lookups/users?for=<page>`, extending the current one | Anyone with the permission of the named page | ID and name. The photo is sent only to people who can view user accounts. |
| Active Organizations / Institutions | `GET /api/v1/organizations/options` (exists) | Already public | ID, name and logo |
| Assigned Organizations / Institutions | `GET /api/v1/admin/organizations/options` (exists) | Anyone with the permission of a page that uses it, limited to their assignment | ID, name and logo |
| Skills | `GET /api/v1/lookups/skills`, replacing the separate skill searches | Any signed-in person | ID and name of active items |
| Qualifications and locations | The current public APIs | Already public | ID and name |
| Roles that can be assigned | `GET /api/v1/lookups/roles` (exists) | Anyone who can manage user accounts | ID and name of roles they may assign (F5) |

**How `for` works.** The server keeps one table. Each entry names a page, the permission it needs and which people it lists:

| `for` | Permission needed | People listed |
| --- | --- | --- |
| `audit-logs` | View audit logs | People who appear in the audit log |
| `coordinator-applications` | Manage coordinators | People who have applied |
| `appoint-coordinator` | Manage coordinators | Active accounts that can be appointed |
| `event-coordinators` | Choose event coordinators | Coordinators who can help with that event. Replaces its separate API. |

An unknown or missing `for` is refused. The person cannot widen the list, because the server chooses the permission and the area limit.

Form options that already come with their own page, such as those for events, resources, announcements, badges and reports, stay as they are. They already use that page's permission. Where they load the same names, they should share the same query.

### Names shown on a page

When a record shows a person, such as an applicant or reviewer, the server sends that person's name with the record. The page does not load the account. The name links to the account only for people with "View user accounts".

### Every place to fix

| Page | Filter, dropdown or name | Extra permission needed today | Fix |
| --- | --- | --- | --- |
| Audit logs | Person filter | None, but it needs a typed ID (F10) | People list |
| Coordinator applications | Applicant filter | View user accounts | People list |
| Coordinator applications | Organization / Institution filter | View all Organizations / Institutions | Organization / Institution list |
| Coordinators | Person to appoint or replace | View user accounts | People list |
| Coordinators | Organization / Institution to assign | View all Organizations / Institutions | Organization / Institution list |
| Volunteers and shortlists | Organization / Institution filter | View all or assigned Organizations / Institutions | Organization / Institution list |
| Volunteers and shortlists | Skill filter | View categories and frameworks | Shared list API |
| Guardian consent | Organization / Institution filter | View all Organizations / Institutions | Organization / Institution list |
| Memberships | Organization / Institution filter | View all or assigned Organizations / Institutions | Organization / Institution list |
| Organization / Institution requests | Link to an existing one | View all Organizations / Institutions | Organization / Institution list |
| Event details | Event coordinator search | None, but it also searches email | People list |
| Coordinators, applications, requests, consent and Organizations / Institutions | Names of applicants, reviewers and appointed people | View user accounts | Name sent with the record |

Step 1.6 checks every other page the same way and adds anything missed.

### Security rules

1. **Least access.** Being signed in is not enough for lists of people. Otherwise any volunteer could download the name of everyone in the system, including children.
2. **Refuse by default.** The server checks the page's permission on every request. The screen is never trusted.
3. **Only relevant people.** A filter lists people who appear in records the person can open. An assigned-area reviewer gets only people from their area.
4. **Only needed details.** Never return email, phone, CID, date of birth, role or account status. If two people have the same name, add the username. A fixed response format enforces this.
5. **No guessing.** Search matches names and usernames, never email. Otherwise it could confirm whether an address is registered.
6. **No bulk download.** Results come in small pages with a search box and the existing request limits. They are never stored in shared caches.
7. **Names are not access.** Choosing a name filters the page. Opening the account still needs "View user accounts".

## Decisions needed

| # | Question | Suggested answer |
| --- | --- | --- |
| D1 | Is 45 the right level of detail? | **Agreed.** Yes. Fewer would mean joining *all areas* with *assigned areas*, or approving with editing, which weakens control. |
| D2 | Should coordinators be able to cancel events and delete drafts? Today only Administrators can. | **Agreed.** Keep it separate (number 26), so you can give it to any role. |
| D3 | Should reports work for custom roles? | **Agreed.** Yes for viewing (number 32): a custom role with "View all volunteers" and "Work with events from all areas" sees all areas, and others are refused. Keep submitting (number 33) for coordinators only, and say so in its description. |
| D4 | Who may see all user accounts? | **Agreed.** Limit any coordinator to their assigned areas. Other custom roles see all accounts, and the description says so. |
| D5 | Is it acceptable that whoever manages user accounts can also see the list of roles? | **Agreed.** Yes. They need it to choose a role. |
| D6 | Who can load names for filters and dropdowns? | Any signed-in person for lists that are not private. For people, only someone who can open the page that uses the list. |

## How each step is worked

1. Check the item against the current code. The code wins if this file disagrees.
2. Write the test first and see it fail when there is a problem.
3. Fix the server first, then the screen.
4. Run the affected tests, lint, types and formatting. Database tests use a disposable database only.
5. Update the guides, then the status and [change log](#change-log) here.
6. Commit the step separately, once approved.

## Step 1: the automatic check

Checking 70 permissions by hand on 589 operations is not practical. The tests build the full table from the permission list itself, so new permissions and routes are covered automatically and the same tests work before and after step 3.

- [x] **1.1 Server, one permission at a time.** Give a test person only that permission. Every operation outside it must return 403, and every operation inside it must pass the permission check. This finds both leaks and permissions that do not work alone.
- [x] **1.2 Server, one permission removed.** Give everything except one permission. Its operations must return 403 unless another permission also includes them.
- [x] **1.3 Actions checked deeper in the code.** Write tests against a disposable database for the 20 actions with no route check:
  - Vimo: the 5 `assistant.*.use` actions
  - Skills and achievements: read and review (all and assigned), settings read and update, `achievement_categories.manage`
  - Reviews: `organizations.requests.review`, `organizations.memberships.manage`, `volunteers.consents.admin_override`
  - Others: `events.manage_all`, `feedback.submit`, `files.view_all`, `files.delete_own`, `locations.read_inactive`
- [x] **1.4 Routes with no declared permission.** Read each of the 174 and confirm it is public on purpose, limited to the person's own records, or checked in the service.
- [x] **1.5 Screens.** For each permission alone, list the menu items and pages that open. Compare them with the server's answer. A page that opens but fails to load, or a permission with no page, is a problem.
- [x] **1.6 Filters and dropdowns.** With only the page's own permission, every filter and dropdown must appear and load. List each one that needs another permission today.
- [x] **1.7 Role-name checks.** List every place that checks a role name instead of a permission. Keep it only where the reason is written down.
- [x] **1.8** Record the results as new F items here.

### Results

| Check | Where | Result |
| --- | --- | --- |
| 1.1, 1.2 | `server/tests/contracts/permissions/test_permission_boundaries.py` | 415 of 415 operations pass. 6 permissions depend on another one. |
| 1.1 real requests | `server/tests/integration/roles/test_permission_access.py` | No leaks. Extra requirements inside the code are listed in the test. F3 to F6 and F13 confirmed. |
| 1.3 | The file above, plus tests for private files, guardian consent and events | The untested actions now have tests. The others already had them. |
| 1.4 | `test_account_without_permissions_reaches_only_own_or_published_data` | 119 private operations with no declared permission were called. 19 opened, all for the person's own or published data. |
| 1.5 | `client/features/permissions/lib/permission-screens.unit.test.ts` | Menus and pages agree. 26 permissions open no page of their own: 10 are used on shared pages, and 16 are F15. |
| 1.6 | [Every place to fix](#every-place-to-fix) | No further filters found. |
| 1.7 | See below | Role checks sorted into keep and change. |

These tests list today's known problems. Fixing one makes its test fail until the entry is removed, so the list cannot go out of date.

**Role-name checks (1.7)**

| Where | Decision |
| --- | --- |
| Coordinator assignments and area limits | Keep. These follow a live appointment, not a permission. |
| Giving, editing or deleting the Administrator role and its accounts | Keep. This stops people giving themselves more access. |
| Viewing and editing another person's full profile, including CID | Keep for Administrators, and say so in the permission's description. |
| Audience of announcements and resources, and labels on feedback and testimonials | Keep. These describe people and do not give access. |
| Reports, the Annual Work Plan and report routing | Viewing changed, following D3. Preparing, submitting and reviewing keep the role check. |
| Area limit on user accounts | Changed, following D4. |

## Step 2: fix the problems

- [x] F1–F15 confirmed or closed as not a problem
- [x] Every leak from step 1 fixed, each with a test that failed before the fix
- [x] The shared lists are built, and every row in [every place to fix](#every-place-to-fix) uses them
- [x] The separate event coordinator search and the unused lookup APIs (F12) are removed
- [x] A test fails if a new route returns a list of people without using the shared API or a written reason
- [x] Tests for each `for` entry prove that:
  - the page's permission alone is enough to load the list
  - a signed-in person without it gets 403
  - only the allowed fields are returned
  - people outside the reviewer's area never appear
  - searching by email finds nobody
  - an unknown `for` is refused
- [x] Step 1 checks pass, apart from items that step 3 resolves

### What was built

| Part | Where |
| --- | --- |
| People list, one entry per page | `server/app/modules/users/services/people_options.py` |
| Names and document details sent with a record | `server/app/modules/users/services/related.py` |
| Account limits for coordinators | `server/app/modules/users/services/management_scope.py` |
| Who may view programme activity | `programme_view_role` in `server/app/modules/reports/services/scope.py` |
| Tests with one permission at a time | `server/tests/integration/roles/test_shared_lookups.py` |
| Check that stops a new duplicate list | `server/tests/contracts/permissions/test_shared_lists.py` |

Adding or removing an event coordinator now uses the person's ID, not their email. The API and client must be deployed together.

## Step 3: simplify

- [x] **3.1** Write the 45 permissions in `server/app/modules/permissions/groups.py` and the built-in roles in `server/app/modules/roles/defaults.py`.
- [x] **3.2** Write a report that lists every existing role and what it would gain or lose. Run it before the migration.
- [x] **3.3** Add a new migration that moves saved roles to the new permissions. A custom role that holds only part of a new permission **must not gain access silently**: it is listed for an administrator to decide.
- [x] **3.4** Compare the detailed actions of all five built-in roles before and after.
- [x] **3.5** Role editor: mark sensitive permissions and explain *all* and *assigned*.
- [x] **3.6** Update Vimo guidance, the API collection, [PERMISSIONS.md](PERMISSIONS.md), [SECURITY.md](SECURITY.md) and [BUSINESS_RULES.md](BUSINESS_RULES.md).
- [ ] **3.7** Ask two non-technical people to set up a role from a written request, such as "someone who only approves events". Change any name they misread.
- [x] **3.8** Run step 1 again. No permission may need a second one to work.

### What was built

| Part | Where |
| --- | --- |
| The 45 permissions and the built-in roles | `server/app/modules/permissions/groups.py`, `server/app/modules/roles/defaults.py` |
| Migration of saved roles, with exact undo | Revision `20261230_0178` |
| Role report, before or after the upgrade | `python -m app.scripts.role_permission_report` from `server/` |
| *Sensitive* labels, and what *all* and *assigned* mean | The role editor |

- **Built-in roles:** compared action by action. Nothing is lost. The only gain is the shared report permission of the two coordinator roles, and the server still allows each only its own steps.
- **Custom roles:** every pair of old permissions was checked, and none gains access. A role that held only part of a new permission loses that part until an administrator decides. The report names each case.
- **Every permission works alone**, apart from the limits written in its description. All of them open their own page except private files, which open from the records they belong to.
- **Coordinators cannot manage each other's accounts.** Sharing the report permission made the two roles equal, which would have allowed a Dzongkhag Coordinator to deactivate a Cluster Coordinator. The server now refuses this directly.
- **Giving access to others** now compares what a role can do, so a person may give out a narrower permission than their own.

## Step 4: check each module

The step 1 table proves the permission check. This step proves what the table cannot: areas, ownership and record status. Work through the modules in this order, with the most sensitive first.

| Module | Main risks to check | Status |
| --- | --- | --- |
| M2 Users and roles | Giving yourself more access, editing an Administrator, accounts outside the area, removing the last Administrator | **Done** |
| M4 Volunteers | Guardian consent and identity details outside the assigned area, reviewing your own entry | **Done** |
| M3 Organizations / Institutions | Editing or approving outside the assignment, private registration documents | **Done** |
| M5 Coordinators | Access after an assignment ends or before clearance is approved | **Done** |
| M6 Events | Other organizers' drafts, approving your own event, attendance on someone else's event | **Done** |
| M7 Certificates and reports | Issuing for an event you do not manage, reports from another area, exports | **Done** |
| M10 System and Vimo | Vimo revealing or changing what the person cannot open, other people's files, email settings | **Done** |
| M8 Content | Drafts and archived items visible to readers, publishing without permission | **Done** |
| M9 Lists and locations | Changing lists with view access only | **Done** |
| M1 Personal use | Opening another person's profile, files, hours or feedback by changing the address | **Done** |

For each module:

- [x] **Allowed:** a person with only this permission finishes the task. Every permission opens its own records on its own. Finishing on screen was checked for four permissions in step 5; the rest are covered through the API.
- [x] **Refused:** a person without it gets 403, and nothing is saved.
- [x] **Outside the area:** a coordinator gets 403 or 404 for a record outside their assignment.
- [x] **Someone else's record:** changing the ID in the address does not open it.
- [x] **Wrong status:** the action is refused when the record is not in the right state.
- [x] **Filters and dropdowns** work with this permission alone and return names only.
- [x] **Lists, search, counts and exports** never include records the person cannot open.
- [x] **Files** follow the permission of the record they belong to.
- [x] **Menu, page, buttons and bulk actions** are hidden without the permission. Menus and pages are tested for every permission (1.5). Buttons and bulk selection are checked in the browser on a sample of pages (step 5).

Also check once, for the whole system:

- [x] Removing a permission takes effect on the next request, without signing in again.
- [x] An expired role, inactive role or deactivated account loses access.
- [x] A person whose coordinator clearance is pending can view but not change records.
- [x] Notifications and emails go only to people who can open the record.

### Results

The tests build two separate Dzongkhags with the same records in each: people, guardian consent, applications, events in every state, attendance, reports, files, feedback, messages and drafts.

| Check | Where | Result |
| --- | --- | --- |
| Another area or another person | `test_module_access.py` | A Cluster Coordinator, a Dzongkhag Coordinator, a volunteer and an applicant each called every operation on the other area's records, and every list, search and export. **Nothing private was shown or accepted.** Only published events are shared between areas, as intended. |
| What each permission shows | `test_module_access.py` | Each of the 45 permissions was given alone. The test lists exactly which records each one shows, so showing anything new fails the build. |
| Deciding on your own record | `test_own_records.py` | Four gaps found and fixed (F18), and two unwanted emails stopped (F19). |
| Losing access | `test_access_changes.py` | A removed or switched-off permission, a changed, expired or switched-off role, and a deactivated or deleted account all lose access on the next request with the same sign-in. Ending an assignment closes its area. |
| Pending clearance | `test_access_changes.py` | The coordinator can view but not change records. |

All of these files are in `server/tests/integration/roles`. Wrong-status rules, Vimo, resources, certificates and email settings are covered by the existing tests of those modules, which also pass. Lists and templates that belong to no area (skills, locations, certificate templates) are covered by the step 1 table.

## Step 5: browser check

Automated browser tests with made-up accounts:

- [x] Each of the five built-in roles: the menu shows only what the role allows, and typing the address of a blocked page shows "You don't have access to this page".
- [x] Four custom roles: approves events only, manages feedback only, manages resources only, views users only. Each finishes its task and sees nothing else.
- [x] An administrator creates a role, assigns it, then removes one permission. The other person loses the feature.
- [x] Moved from step 4: a task is finished on screen with a single permission, and the buttons for other actions are hidden.

### Step 5 results

First, every dashboard page without a record ID was opened by nine accounts: the five built-in roles and the four custom roles. This was a one-time check. It found F21 to F25, and writing the permanent tests found F26 and F27.

The permanent tests are in `client/tests/e2e/permissions.spec.ts` and run in CI:

- **Built-in roles:** each menu is compared with an exact list, so a new or missing link fails the build. A few pages outside the role are opened by typing the address. The server must not refuse any request while this happens.
- **Custom roles:** each person finishes the task, and other pages are blocked.
- **View-only lists:** a coordinator gets no buttons, bulk selection or working switches on three lists where an Administrator has them.
- **Losing a permission:** the person loses the page and the menu link on the next page load, without signing in again.

One thing to know before release: a custom role without "Use Vimo" no longer shows Vimo. All built-in roles have it.

## Step 6: release checks

- [ ] Back up the database, then run the role report (3.2) on a copy of the real roles. **Needs you:** approve what each custom role becomes.
- [ ] Deploy the API and client together, run the migration, and compare role access before and after.
- [ ] Repeat the step 5 checks on the test server.
- [ ] Keep the step 1 checks in CI, so a new route or permission without a rule fails the build.

**Ready for production when:** steps 1 to 5 pass, no F item is open, every custom role has been reviewed, and the test server check is finished.

## Change log

| Date | Change |
| --- | --- |
| 30 December 2026 | Step 5 built. Added and fixed F21–F27. |
| 30 December 2026 | Step 4 built. Fixed F17 and added and fixed F18–F20. |
| 30 December 2026 | Step 3 built. D1, D2 and D5 agreed. Fixed F1, F2, F7, F8, F13, F15 and F16, and added F17. |
| 30 December 2026 | Step 2 built. Fixed F3–F6, F9–F12 and F14. |
| 30 December 2026 | Step 1 built. Confirmed F1–F6 and added F13–F15. |
| 30 December 2026 | Added shared name lists for filters, dropdowns and names across all features (F9–F12, D6). |
| 30 December 2026 | Reviewed the current permissions and wrote this plan. |
