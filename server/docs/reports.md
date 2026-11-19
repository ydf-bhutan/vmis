# Role-based reports

The Reports module is protected by `reports.read` and uses existing
VMIS event reports, registrations, attendance, coordinator assignments,
Organizations / Institutions and geography. It does not introduce a second event,
feedback, volunteer-profile or service-hour source of truth.

The Administrator sees seven surfaces that answer separate questions:

- Overview: system activity and recent evidence.
- Dzongkhag reports: event reports submitted by active Dzongkhag coordinators.
- Cluster reports: event reports submitted by active School/Cluster coordinators.
- Event & Activity reports: events and recorded participation.
- Volunteer Participation: event attendance history, not profile management.
- Report Submissions: reports actually received.
- Consolidated Reports: available source evidence for administrator consolidation.

Filters are server-side and exports include every matching authorized row rather
than only the visible page. Attendance counts only active registrations marked
`PRESENT`; a registration and attendance are never treated as the same metric.

The main sidebar also presents the role-specific reporting hierarchy for
Dzongkhag Coordinators (five pages) and School/Cluster Coordinators (three pages).
The current authenticated-user contract exposes active role codes so the client
can select one hierarchy deterministically; Administrator takes precedence for a
multi-role account, followed by Dzongkhag Coordinator and School/Cluster
Coordinator. School/Cluster report tracking is presented as **My Reports**.
Coordinator results are additionally constrained by live Organization /
Institution or Dzongkhag assignments. Hidden sidebar links are not an
authorization boundary: the server rejects report kinds outside the actor's
reporting role, and **My Reports** returns only reports submitted by that actor.

Event reports persist `DRAFT`, `SUBMITTED`, `RETURNED`, and `APPROVED` status.
Cluster submissions first enter Dzongkhag review; a Dzongkhag Coordinator can
return them with a reason or forward them to the Administrator. The Administrator
can then approve or return them. Every transition rechecks the reviewer's live
assignment scope, locks the report, and writes audit/outbox records in the same
transaction.

VMIS does not currently define reporting deadlines or a separate periodic report
document. The module therefore does not invent overdue reports. Consolidated
surfaces compare the authoritative event reports and recorded activity evidence.
