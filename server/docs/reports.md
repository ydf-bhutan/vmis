# Role-based reports

## Ask Vimo

Reporting staff can ask Vimo about activity and participation metrics, changes between periods, recurring topics in saved reports, evidence gaps and draft briefings. The header opens the same chat with the current report page filters and selected Y-VIA or UPSHIFT tab. Vimo links to its report sources. It distinguishes recorded support requests, received support and funding, and can check saved UPSHIFT session figures against linked finalized attendance.

A reporting query covers up to 366 days and samples up to 12 activity or programme records per period for qualitative and evidence review. A historical participation check needs at least eight recent equal-length periods with completed events and enough variation to establish a baseline. Report excerpts are available only to loopback Ollama. Other providers receive figures, field presence and limited theme labels.

## Reporting pages

The Reports module is protected by `reports.read` and uses existing
VMIS event reports, registrations, attendance, coordinator assignments,
Organizations / Institutions and geography. It does not introduce a second event,
feedback, volunteer-profile or service-hour source of truth.

The Reports navigation provides Programme reports and Report submissions. Administrators configure Report routing under Settings. Programme reports includes an Overview tab for analysis and a Prepare a report tab with a link to the Resource Library. A coordinator's assignment is selected by default when there is exactly one available scope. Report submissions provides a paginated inbox with title search and a report type filter. Coordinators open a separate editor to upload a PDF.

The overview uses Bhutan business dates and assigns events to periods by their start date. Attendance rates use verified present records divided by resolved present and absent records at completed events. The event table shows unresolved and unmarked attendance separately. Verified hours use verified service-hour records for completed events. Unique attendance counts each volunteer once per period. Comparisons count shared events under each linked area or Organization / Institution. The administrator's active-volunteer metric is a current snapshot and appears with new volunteer registrations only for the system-wide selection. Ratings use the standard five-point overall question where available, and feedback links and excerpts require access to the event's feedback.

The overview and Vimo event performance lookups check both the active role and its live assignments. VMIS currently assigns one role per account. Vimo samples up to 12 completed events ordered by waitlist, capacity and resolved turnout for demand analysis. It can cite event links only when the caller can open them.

Y-VIA preparation shows activities, recorded partners, outcomes and initiatives, and volunteer and coordinator registrations. It marks completed activities with missing reports. For UPSHIFT, select finalized session records for the relevant month to see recorded attendance, unique attendees and training hours. Training hours sum the durations recorded for the selected sessions. Annual Work Plan preparation shows a historical activity and participation baseline for the selected Dzongkhag. Each preparation view lists fields to complete manually.

Cluster coordinators can submit Y-VIA progress reports, UPSHIFT progress reports and UPSHIFT monthly check-ins for a live Organization / Institution assignment. Dzongkhag coordinators can submit an Annual Work Plan or a Dzongkhag summary and handle reports routed to their assigned Dzongkhags. Administrators receive forwarded and direct submissions from all scopes. The private PDF is the submitted document, so the workflow can accommodate template changes.

Report routing supports cluster to Dzongkhag to administrator, or cluster directly to administrator. Dzongkhag submissions always go to administrators. A Dzongkhag coordinator can forward an incoming PDF on its own or send a summary PDF with selected source submissions from the same Dzongkhag and period. Existing PDFs retain their route when the setting changes. The inbox opens PDFs in an inline viewer. The backend checks assignment, operation permissions, ownership and routing before accepting a submission or issuing a private PDF preview or download URL.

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

The Administrator overview includes a gender-wise distribution of all active,
enrolled volunteers in the selected Organization / Institution or Dzongkhag
scope. This is distinct from verified event participation. Missing profile
values and “Prefer not to say” remain separate categories; the report does not
infer gender.

The current authenticated-user contract exposes active role codes. The overview prioritizes Administrator, then Dzongkhag Coordinator, then Cluster Coordinator when an account has several roles. The submission page exposes the inboxes and submission options authorized by the account's grants.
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

## YDF programme reporting

The Reports pages keep the existing operational tables and add three reporting
workflows that use the supplied YDF templates.

- **Y-VIA progress** is available in Cluster My Reports, Dzongkhag Cluster
  Reports, and Administrator Cluster & Dzongkhag Reports. Open a saved period
  from the scoped queue or select an Organization / Institution and date range.
  Completed events are grouped by their Bhutan start date. The report uses
  submitted or approved event reports and flags activities still missing one.
  Submission requires at least one source report. Shared activities show
  event-wide verified attendance and are marked as shared. Multiple reports can
  be created for the same Organization / Institution and reporting period. Each
  saved report has its own ID, status, attachment and review history, and appears
  as a separate row in the report table. New and cumulative
  registrations count distinct people by first recorded qualifying volunteer
  affiliation or coordinator assignment. Deleted accounts and records without
  the necessary enrollment or affiliation dates are excluded. Financial totals
  are entered for the period to avoid counting shared or recurring funding more
  than once. Drafts are editable within the assigned Organization / Institution;
  their submitting Cluster Coordinator can delete drafts and returned reports.
  Reports under review or approved cannot be deleted.
  Submission snapshots the source activities and counts, then goes to Dzongkhag
  review and Administrator approval. Returning a report reopens it for editing.
  Draft and reviewed exports use the existing Y-VIA DOCX template. PDF conversion
  uses the same LibreOffice configuration as event report exports.
- **UPSHIFT** uses one record per Organization / Institution and month for the
  progress DOCX and monthly check-in PPTX. The assigned Cluster Coordinator records
  the monthly indicators and the programme-to-date figures in separate sections.
  Linked completed events are checked against the Organization / Institution
  and month. Coordinators can import recorded hours and attendance places from
  linked sessions with finalized attendance. Shared activities and sessions
  outside the reporting month cannot supply figures for an institution.
  Programme reach, training completion, and budgets can be entered using
  supporting evidence.
  Missing figures stay blank in the editor and appear as “Not reported” in
  exports. The progress report calculates utilization from the entered budget.
- **Annual Work Plan** is available to Administrators under System Reports.
  The year selects a saved plan with strategic actions, owners, month ranges,
  amounts, funding, outcomes, comments, notes and recorded endorsement details.
  Status uses each action's due date and recorded completion date. Completed
  VMIS activities in the plan year can be linked to actions. The XLSX uses the
  supplied Y-VIA workbook layout.

The optional **Draft overview with Vimo** action uses the configured provider
and the existing Vimo rate limit. It sends only the period and aggregate
figures, then displays a proposed overview. The user chooses whether to insert
it into the editable report. The workflow does not send participant identities,
event titles, attachments or other report text to the provider.

Migrations `20261129_0128` through `20261129_0130` add the three report tables.
