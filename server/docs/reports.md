# Role-based reports

The Reports module is protected by `reports.read` and uses existing
VMIS event reports, registrations, attendance, coordinator assignments,
Organizations / Institutions and geography. It does not introduce a second event,
feedback, volunteer-profile or service-hour source of truth.

The role-specific sidebar exposes these reporting surfaces:

- Cluster Coordinator: Overview, Volunteer Reports, Event & Activity Reports,
  School Reports, Skills & Achievements, and My Reports.
- Dzongkhag Coordinator: Overview, Volunteer Reports, Event & Activity Reports,
  School Reports, Skills & Achievements, Cluster Reports, and My Reports.
- Administrator: Overview, Volunteer Reports, Event & Activity Reports,
  School & Institution Reports, Skills & Achievements, Cluster & Dzongkhag
  Reports, and System Reports.

The Administrator's Cluster & Dzongkhag Reports page keeps both submission
queues in tabs. The Dzongkhag Coordinator's My Reports page provides the
consolidated report editor. Older route aliases remain available for existing
links but are not duplicated in the sidebar.

Filters are server-side and exports include every matching authorized row rather
than only the visible page. Attendance counts only active registrations marked
`PRESENT` after any required attendance review is resolved; a registration and
attendance are never treated as the same metric. Skills and achievements include
only approved records that require verification. Certificates include only
issued, non-revoked event certificates. Both use the existing portfolio visibility
and event-assignment scopes. Skills and achievements are charted by earned date;
issued certificates use event date. Portfolio records have no school or Dzongkhag
foreign key, so those location filters are intentionally hidden on that page
instead of implying an unsupported filter.

School attendance comparisons use verified present registrations divided by all
registered volunteers for each Organization / Institution. Unresolved attendance
reviews are excluded from the verified numerator, and entities without registered
volunteers are omitted from rate comparisons.

The main sidebar presents the role-specific reporting hierarchy.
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

Dzongkhag Coordinators can save, edit, delete and submit one consolidated report
per Dzongkhag and period. A submission requires at least one Cluster report that
has already been forwarded beyond Dzongkhag review, plus activities, outcomes,
challenges and recommendations. Its selected source-report IDs are persisted so
later reports do not silently enter an already submitted consolidation. The
Administrator can review, return or approve the submitted document; returned
documents remain editable by their owner.

VMIS still does not define reporting deadlines. The module therefore identifies
completed events without reports but does not label them overdue. Consolidated
statistics count distinct source events, distinct volunteers and verified
attendance records separately. Status is presented in report tables rather than
duplicated as KPI cards or charts.

CSV and XLSX exports are generated server-side from every matching authorized
row. PDF export uses the same complete CSV result in the client and paginates all
rows rather than exporting only the visible table page. Administrators can save,
edit and delete System Reports; each stores its generated data snapshot and
editable conclusions, and can be exported as DOCX, XLSX or PDF.
