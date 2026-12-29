# VMIS email templates

All outbound mail uses one shared layout and purpose-specific copy in
[`app/modules/emails/templates`](../app/modules/emails/templates). The existing
job queue, workers and SMTP transport remain the only delivery pipeline.

## Template set

| Email                    | Content and action                                                                                                                                                                                                                     |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Email verification / OTP | A six-digit, selectable code; instructions to use the open verification page; one-use expiry in Bhutan time; no unrelated dashboard button                                                                                             |
| Account invitation       | What VMIS is, how to choose a password, one-use expiry, and what to do with an unexpected invitation                                                                                                                                   |
| Password recovery        | Why the message was sent, a reset button with a copyable fallback link, expiry, and reassurance that ignoring it leaves the password unchanged                                                                                         |
| Account notice | What changed and when, and what to do if it was unexpected. No button, code or sign-in link |
| Workflow owner update    | Approved, verified, changes requested, not approved or cancelled; a clear next step                                                                                                                             |
| Reviewer request         | Submissions awaiting review, grouped into one email per reviewer, with one reminder after about three days, with links to the appropriate management screen; no private answers or reviewer notes in the email                                                                                                        |
| General notification     | Existing system, event, recognition or custom subject/body inside the same escaped layout, with its optional application action. Known event and certificate notices also get guidance (`NOTIFICATION_COPY`) and current event details |
| Transactional message    | Required plain-text content rendered into the shared layout and HTML/text MIME parts                                                                                                                                                   |

`content.py` defines the copy and fixed workflow destinations. `layout.py` owns
the HTML and plain-text output. `services/templates.py` still validates the
current recipient, action token/challenge, notification preferences and reviewer
scope immediately before rendering. Already queued jobs use the new templates
when they are next rendered; sent messages cannot be changed.

Every message has the YDF logo and Young Volunteers In Action heading, short title,
greeting, readable paragraphs, optional event details, single primary action and
numbered next steps, a sign-off, and a footer with YDF's social links, contact
details and legal links. The greeting uses the recipient's first name from their
profile and falls back to "Hello,". Contact facts live at the top of `layout.py`;
keep them aligned with the website footer and `client/features/legal/legal-details.ts`.
Record IDs are used only inside links and are never shown as text.

The HTML uses presentation tables, inline styles, system fonts, a 680-pixel maximum
width, Outlook fallbacks, self-wrapping footer columns and a small mobile media
query. It contains no scripts, tracking pixels, remote images, embedded forms or
external font requests. The logo and social icons in `templates/assets` are attached
to each message (`multipart/related`, about 35 KB encoded) and referenced by `cid:`,
so they show without loading remote content. Event details are read when the email
is rendered and never include the meeting link.
HTML is generated from escaped values. Action links accept only absolute HTTP(S)
URLs without embedded credentials or control characters; built-in actions use
the configured frontend origin and fixed application paths.

The legacy `TransactionalContent.html` input remains accepted for queued/caller
compatibility but is deprecated and no longer emitted verbatim. The required
`text` field is authoritative; it supplies both plain text and safely generated
HTML. There were no application callers supplying custom HTML at this change.
The former notification `email_html` helper delegates to this same renderer.

## OTP copying

The six digits are a single text node without inserted spaces, links or hidden
duplicate codes. Visual spacing uses CSS, so selecting the code copies the exact
digits, including leading zeroes. The code is not put in the subject, preheader,
URLs, job context or logs. Existing server-owned hashing, expiry, attempt limits,
single use and late-delivery suppression remain in force.

A custom **Copy code** button cannot work consistently across email clients:
clipboard access needs scripting, which most inboxes block. See
[Mailchimp's HTML email limitations](https://mailchimp.com/help/limitations-of-html-email/).
The template therefore keeps the code easy to select without presenting a
nonfunctional button. Native copy/autofill controls depend on the mail app and
operating system; their availability is not a promise made by this template.
The VMIS verification input retains `autocomplete="one-time-code"`.

## Preview and validate

Generate synthetic previews from `server/`:

```powershell
uv run python -m scripts.preview_emails
```

Open `server/tmp/email-previews/index.html` to browse HTML and plain-text examples.
The gallery covers every workflow domain and system notice, plus account,
verification and generic-message examples. Previews inline the attached images. No database, dotenv,
SMTP or external service is accessed. All recipients, links and codes are fake.

From `client/`, render the examples in installed Chrome:

```powershell
node scripts/verify-email-templates.cjs
```

This checks all templates at 320, 768 and 1440 pixels, code selection, links,
unsupported active elements, shell width, overflow and an inline-only OTP
fallback. Screenshots are written beside the generated examples. Browser
rendering is not an inbox-client compatibility certification: verify actual
Gmail, Outlook and Apple Mail behavior with test recipients before claiming it.

Focused server tests:

```powershell
uv run pytest tests/unit/emails tests/unit/notifications -q
uv run pytest tests/providers/emails/test_email_smtp.py -q
```

The SMTP provider test uses a synthetic local TLS listener, never an external
mail server. Email/notification integration suites need a migrated disposable
`TEST_DATABASE_URL`; follow [testing precautions](../../docs/TESTING.md). No
migration, seeding or SMTP configuration change is needed for the templates.
