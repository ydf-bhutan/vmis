# Overall feedback

The overall feedback domain collects product-level VMIS feedback independently
of event feedback. Any authenticated user can submit the currently published
form and review their own submissions. Users with `feedback.delete_own` can
delete their own submissions. Administrators can review
responses through Summary, Question and Individual views, export view-specific
data, delete responses and publish new immutable form versions.

## Authorization

- Authentication is sufficient to read the published form, submit feedback and
  read the caller's own submission history and detail.
- `feedback.delete_own`: delete only the signed-in user's own submissions.
- `feedback.view`: read submissions, written responses and aggregate analytics.
- `feedback.export`: download filtered CSV or XLSX data.
- `feedback.delete`: delete any feedback submission and its answers.
- `feedback.settings.manage`: edit a draft and publish a new form version.

`feedback.delete_own` is initially granted to the standard authenticated roles,
including applicants, volunteers and coordinators, and can be changed through
role permission administration later. Administrative permissions are granted to
`ADMIN`. Owner reads and deletes include the
authenticated user's ID in the database predicate, so another user's UUID is
returned as not found. No owner edit route exists. Client gates are
presentational; every route enforces authentication, ownership or its
administrative permission on the server.

## Form and submission rules

`feedback_form_versions` owns an ordered set of `feedback_questions`. Only one
version is published, and its questions are immutable. Editing settings creates
or updates a draft; publishing archives the previous published version and
promotes the draft transactionally. A stable `question_key` groups a logical
question across versions while each submitted answer retains the exact versioned
question and prompt.

In the question manager, completing an add, edit, reorder or removal saves the
form and publishes it automatically. The client blocks overlapping changes and
retains a failed change for retry. If saving succeeds but publishing fails, retry
publishes the saved draft; a previously saved unpublished draft can also be
published from the manager.

Questions support ratings (1â€“5), linear scales (starting at 0 or 1 and ending
from 2 to 10, with optional endpoint labels), multiple choice, checkboxes, short
answers and paragraphs. Existing TEXT questions remain readable as paragraphs.
Choice questions have 2â€“50 distinct options; the server validates selections
against the published question and enforces a single selection for multiple
choice. Written answers are trimmed, limited to 1,000 characters, and reject
unsupported control characters. Optional questions may be skipped.

In **Manage questions**, choose **Face rating** as the answer format to show
five labeled faces in the respondent form. A face rating uses the same numeric
answers, analytics, response history, and exports as a star rating. Changing
only the display format preserves the question key and its historical analysis.

Required active questions must be answered, inactive questions cannot be
submitted, and the submitted form must still be current. Request models reject
unknown fields so clients cannot set ownership, role, status or timestamps. The
client supplies a request UUID and the database enforces one result per
user/request pair so a retry does not create a duplicate. A transactional,
per-user 60-second cooldown returns `429` with `Retry-After` for a different
rapid submission.

## Dashboard invitation

The dashboard home can invite signed-in accounts with the existing
`feedback.submit` dashboard permission to answer the published form. The
invitation is quiet during onboarding, other pages, dialogs, or use of the
assistant. It waits until the second eligible dashboard home visit and 30
seconds in the foreground of that visit. Visits starting within 30 seconds
are counted together. Foreground time pauses after one minute without activity
or while an overlay is open. Focused text fields and recent clicks or typing
defer the invitation.

The browser coordinates timing for each account across tabs. It shows the
invitation once per session, with a new session after 30 minutes without
eligible dashboard activity. Both dismissal controls snooze it for 30 days.
An existing response for the published version suppresses the invitation,
including responses submitted through the full Feedback page. If the browser
cannot coordinate state across tabs, the invitation stays hidden. The Feedback
page remains available.

The card uses the first active face rating in form order. If there is none, it
uses the overall five-point rating, then the first required or optional rating.
It can send that answer directly when there are no
other required questions. When other required questions are present, the
invitation opens the full form with the selected rating. The handoff
is tied to the account and form version and stays in memory. A newly published
form must be reviewed before sending. Retries use the original request UUID.

Written feedback is stored as plain text and rendered through React text nodes;
HTML and JavaScript are never interpreted. SQLAlchemy binds database values
rather than concatenating them into SQL, and search escapes wildcard input.
CSV/XLSX exports neutralize spreadsheet-formula prefixes. Feedback attachments
are not supported, so this domain has no upload surface or executable-file path.

## API

Submitter routes:

- `GET /api/v1/feedback/form` includes `has_submitted` for the signed-in account
  and current form version.
- `POST /api/v1/feedback/submissions`
- `GET /api/v1/feedback/submissions/me`
- `GET /api/v1/feedback/submissions/me/{submission_id}`
- `DELETE /api/v1/feedback/submissions/me/{submission_id}`

Administrator routes:

- `GET /api/v1/admin/feedback/submissions`
- `GET /api/v1/admin/feedback/submissions/{submission_id}`
- `DELETE /api/v1/admin/feedback/submissions/{submission_id}`
- `GET /api/v1/admin/feedback/analytics`
- `GET /api/v1/admin/feedback/qualitative`
- `GET /api/v1/admin/feedback/export?format=csv|xlsx`
- `GET|PUT /api/v1/admin/feedback/settings`
- `POST /api/v1/admin/feedback/settings/publish`

List, analytics and written-response routes support bounded pagination and
role/date/search filters with controlled sorting. Export applies matching
filters and accepts `view=summary|question|individual`: summary produces numeric
and choice counts and percentages, question produces answer rows, and individual
produces one row per submission with question columns. Deletion transactionally
cascades through the associated answers. Owner-list summaries include a bounded
preview of the first written answer for the testimonial-style feedback history;
the owner-detail route returns the complete answers.

Removing a question publishes a new immutable form version. Answered questions
remain attached to the archived version, so historical submissions preserve the
original prompt, type and answer. Settings exposes `has_answers` so the client
can explain this preservation behavior before removal.

## Migration and rollout

Revision `20261103_0085` creates the form, question, submission and answer
tables; seeds the four permissions and role grants; and publishes version 1 with
five standard rating questions and four written questions. Revision
`20261103_0086` safely replaces an untouched default form so only the overall
experience rating is required; customized forms are not changed. Administrators
can change the required state of every question. Revision `20261104_0087_feedback` adds
the authenticated-user submission cohort and removes the former 50-character
minimum for written-question configuration. Revision `20261104_0088_feedback` adds the
administrator response-deletion permission. Revision `20261105_0089_feedback` adds the
separately configurable owner-deletion permission and its initial role grants.
Revision `20261113_0091` adds question configuration and choice answers while
retaining old questions and responses. It refuses downgrade while new question
formats or incompatible answers exist.
Revision `20261213_0151` seeds a face rating first in the form and any open
draft. It preserves the wording and key of an active overall rating. If a
custom form has no active overall rating, it adds an optional question and
keeps the existing required questions. A form at the 100-question limit
reuses an active rating when available. The seed retains older versions and
their responses on rollback.
Revision `20261213_0152` reduces the untouched default form to an overall face
rating, an optional ease-of-use rating, and an optional improvement question.
It retains the original question keys and archived responses. Customized forms
and unpublished drafts are left for administrators to manage.
Upgrade the database with
the matching application release. Downgrade refuses to discard collected submissions
or restore constraints that existing data violates.

Earlier feedback revisions were validated from an empty disposable PostgreSQL database.
Revision 20261113_0091 still needs a disposable-database migration check. Verify
the applied revision before rollout.
