# Security and reliability boundaries

This guide records implemented safeguards and source-visible limitations. It is not a penetration test, compliance finding or production-readiness certification. No real credentials, personal records, providers or production systems were accessed in the documentation review.

## Identity and browser/API boundary

Account administration rejects programme fields. Private portfolio reads require owner profile permission or the relevant staff directory permission and current scope; `users.read` alone is insufficient. Administrators (ADMIN role) can also read and edit any profile, including CID, through `/api/v1/admin/users/{user_id}/portfolio`; edits are audited by field name. Owner writes cannot select another user, grant roles or set review status. See [portfolio authorization](PORTFOLIOS.md#administration-and-authorization).

Unverified accounts cannot log in, refresh a session or use ordinary bearer APIs.
Password-proven verification credentials carry a separate JWT type and no private
permissions. Email OTPs use six digits, a maximum ten-minute lifetime, five failed
attempts, a 60-second resend cooldown and five requests per hour. A keyed verifier
bound to a random challenge prevents cheap offline guessing from a database-only
leak; workers derive the code without placing plaintext in outbox/job context.
Verification consumes the challenge and rotates the account credential version,
so former unverified access/refresh sessions and verification credentials cannot
become usable afterward. Password proof also sets a 15-minute HttpOnly, SameSite
Lax cookie scoped to the email-verification endpoints, with Secure following the
refresh-cookie configuration. Resume validates current password/email/version,
active/deleted state and token expiry; it restores challenge metadata without
resending or extending expiry. Cookie operations validate Origin and disable
caching. Confirmation creates a new verified refresh session in the same locked
transaction and clears the pending cookie. Logout, normal login and explicit
verification cancellation also clear pending verification. No password, entered
OTP or verification credential is persisted in browser storage.
These controls follow [OWASP OTP handling guidance](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#one-time-password-otp-handling-and-storage);
email verification is ownership confirmation, not a claim of MFA.

[Auth security](../server/app/modules/auth/services/security.py) uses pwdlib's recommended Argon2 password hashing, random refresh secrets with DB hashes, signed HS256 access JWTs and password credential versions. [Auth service](../server/app/modules/auth/services/auth.py) applies active/nondeleted account checks, row locking, dummy password verification and specific failed-login lockout. [Authorization](../server/app/modules/permissions/services/authorization.py) reads current user state rather than trusting a submitted role.

Refresh cookies are HttpOnly, SameSite Lax and auth-path scoped, with Secure controlled by configuration. Login/refresh/logout validate Origin against configured trusted origins plus API origin; missing Origin is accepted only in development. CORS uses explicit allowlisted origins and credentials. Do not describe this as a universal CSRF-token solution or application-level HTTPS enforcement.

[Client access token](../client/features/auth/lib/access-token.ts) is memory-only. Refresh is deduplicated; private JSON calls attach a bearer and retry once after 401. Logout clears refresh state but does not blacklist every existing access JWT. Password/status changes provide additional invalidation. Keep tokens out of localStorage, persisted query caches and logs.

## API admission and credential attempts

The [policy registry](../server/app/core/rate_limit_policies.py) defines the provisional starting values below. Rates are requests per window and bursts are immediately available permits. A deployment-wide admission budget precedes per-email, challenge and actor state. Bearer requests use the verified user UUID after signature, live account and credential-version checks. Source budgets run before request-body decoding and Turnstile. See [deployment and rollout](DEPLOYMENT.md#redis-admission-and-rollout).

| Policy ID | Routes and shared identity | Sustained rate | Burst | Redis outage when enforced |
| --- | --- | ---: | ---: | --- |
| `capacity` | All admitted `/api/v1/*`, one budget per deployment | 18,000 / 60 s | 3,000 | Open |
| `credential_capacity` | Password proof, signup and password setup/reset, shared across the deployment before Argon2 work | 720 / 60 s | 36 | 503 |
| `source` | All admitted `/api/v1/*` except recovery, per source | 3,000 / 60 s | 600 | Open |
| `public_search` | Public events, coordinators, qualifications, resource list/categories/attachments, locations network and search, per source | 600 / 60 s | 150 | 503 |
| `actor` | APIs that resolve the normal bearer user, including notification and Vimo connection attempts, per actor | 240 / 60 s | 80 | Open |
| `write` | Other authenticated POST, PUT, PATCH and DELETE, per actor | 90 / 60 s | 30 | 503 |
| `export` | Authenticated export and PDF routes, shortlist selection preview and PDF report, and consolidated report preview, per actor | 12 / 60 s | 4 | 503 |
| `upload` | File upload initiation/completion and multipart initialization, part presigning and completion, per actor | 60 / 60 s | 24 | 503 |
| `password_source` | Login, verification-session start, password change, self-deletion, MFA setup and disable, per source | 90 / 60 s | 30 | 503 |
| `password_account` | Login and verification-session start, shared by normalized email | 30 / 600 s | 15 | 503 |
| `current_password` | Change password, self-deletion, MFA setup and disable, per actor | 10 / 60 s | 6 | 503 |
| `account_link` | Administrator invitation and recovery links, per recipient user, always enforced | 1 / 60 s | 1 | 503 |
| `signup_source` | `POST /api/v1/auth/register`, per source | 30 / 60 s | 15 | 503 |
| `signup_recipient` | Same route, normalized email | 4 / 600 s | 3 | 503 |
| `recovery_source` | `POST /api/v1/auth/forgot-password`, per source, independent of login | 20 / 600 s | 20 | Generic 202, skip delivery |
| `recovery_recipient` | Same route, normalized email, ten-minute delivery cooldown | 1 / 600 s | 1 | Generic 202, skip delivery |
| `reset_source`, `reset_actor` | `POST /api/v1/auth/set-password`, source then verified account-link owner | 30 / 60 s, 6 / 60 s | 15, 4 | 503 |
| `verification_send` | `POST /api/v1/auth/email-verification/request`, separate source and verified recipient actor budgets | 30 / 60 s each | 15 each | 503 |
| `verification_check` | `POST /api/v1/auth/email-verification/confirm`, separate source and verified actor budgets | 60 / 60 s each | 24 each | 503 |
| `verify_resume` | `POST /api/v1/auth/email-verification/resume`, separate source and verified actor budgets | 120 / 60 s each | 40 each | 503 |
| `mfa_source` | `POST /api/v1/auth/mfa/login` and `/mfa/confirm`, per source | 60 / 60 s | 24 | 503 |
| `mfa_challenge` | MFA login, per bounded, HMAC-protected challenge | 10 / 300 s | 8 | 503 |
| `mfa_actor` | MFA login after challenge validation, authenticated confirmation and disable, per actor | 12 / 60 s | 6 | 503 |
| `refresh_source`, `refresh_actor` | `POST /api/v1/auth/refresh`, source then owner of a live refresh session, before rotation | 360 / 60 s, 24 / 60 s | 120, 12 | 503 |
| `stream_source`, `stream_actor` | `GET /api/v1/me/notifications/stream` and `POST /api/v1/assistant/chat/stream` connection attempts | 240 / 60 s, 24 / 60 s | 80, 8 | 503 |

Health, CORS OPTIONS, logout and verification cancellation bypass admission so liveness, preflights and credential cleanup work independently of Redis. `/health/ready` and `/health/worker` share one dependency check per API process for five seconds, so repeated calls cannot multiply database, storage, scanner or Redis work. Root and framework metadata are outside the API prefix. Workers and Beat use private broker connections and make no exempt application HTTP calls. Storage presigned PUTs go directly to storage and are bounded by the file-session and storage policies. Multipart abort retains the ordinary authenticated write budget. Every other API route is covered by deployment and source admission, including HTTP errors from invalid requests. There is no bypass for a client-supplied header, private source address, role or internal caller.

Redis GCRA uses server time and advances a per-key theoretical arrival by one refill interval for each admitted request. A full bucket admits its burst immediately and refills one permit at a time. Keys expire when all permits would be available again. An enforced denial makes no changes to any budget in the same atomic stage. A shadow denial leaves that bucket unchanged. The earlier source stage remains charged when later identity admission or a domain check fails. Denials return VMIS `detail`, no-store and whole seconds rounded up in `Retry-After`. Recovery suppresses recipient throttling and applicable dependency failures behind the same accepted response and a minimum response delay. Source quota exhaustion returns a uniform 429. Only admission budgets produce `Retry-After` before password proof. CORS exposes the header to the configured browser origin.

PostgreSQL serializes password checks across login, email-verification session start, password change, self-deletion and MFA setup/disable. The observation period extends for 15 minutes after each failure. Five failures in the same sequence trigger a 30-second cooldown. Further groups of five trigger two minutes and then 15 minutes. A gap of 15 minutes clears the partial failure count and one hour without failed password verification resets escalation. Blocked requests leave the deadline and failure history untouched. A verified password clears password failure state at the password-proof stage. A valid invitation or recovery link resets the password state and revokes existing sessions through the existing transaction. An account's administrative status is independent of credential failures. Existing cooldown deadlines survive the migration. Unknown, inactive and locked public logins use the same 401 response, no-store and dummy Argon2 work. Database contention and system load can still affect timing.

MFA login, enrollment and disable keep their PostgreSQL user-row lock and five-attempt, 15-minute factor cooldown. Factor attempts during login count only after challenge validation. At 50 consecutive failed TOTP guesses against an enrolled secret, further TOTP attempts require recovery proof. A one-time 128-bit recovery code can restore access, and password reset continues to require the enrolled factor at sign-in. Email verification keeps its own durable OTP and message limits. VMIS uses the NIST ceiling to bound the lower-entropy factor and keeps temporary password cooldowns to limit targeted lockout. [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html#rate-limiting-throttling)

Notification stream leases cap active connections across workers at five per actor and 1,000 per deployment. Leases renew every ten seconds and expire after 45 seconds. A slow or failed renewal is tolerated until the lease would expire. A lost lease closes the stream so the browser can reconnect with backoff and reconcile via REST. Vimo retains its Redis provider cap of one active operation per user and 50 across the deployment at defaults. Its PostgreSQL request budget defaults to 20 per user per minute, and its existing usage budgets remain in force. Neither stream holds a DB transaction open between events.

## Authorization, ownership and confidentiality

See the [permission model and route review](PERMISSIONS.md) for the assignable permissions, API policy coverage, frontend gates and rollout.

- Database-derived permissions, active roles/expiry and live target assignments matter. Custom roles can have grants; a role label or UI gate alone is insufficient.
- Domain reads and actions must preserve object scope. Coordinator directory visibility and managed-user area scope differ; see [business rules](BUSINESS_RULES.md).
- Guardian consent data and file downloads require dedicated owner/reviewer checks. Authorized volunteer detail still contains personal DOB/phone/address; it is not public/non-sensitive data.
- Domain document URLs authorize the exact attached file; broad file visibility does not permit attaching someone else's evidence.
- User deletion retains history and identity data. It is not privacy erasure or anonymization. Requirements for erasure/retention remain an owner decision.
- Review state and policy must be rechecked inside the mutation, including concurrent requests. Audit/outbox failure must not leave a partial approval/file promotion.
- Public certificate verification shows only allowlisted facts and never the CID, internal IDs or revocation reasons. Certificate facts are signed (Ed25519/RSA-PSS) and each issued PDF's SHA-256 is stored, so record or file changes are detectable. The endpoint has its own rate limit and `no-store`/`noindex` headers. See [certificate signing](../server/docs/certificate-signing.md#how-a-certificate-is-made-checkable).

## File trust and presigned capabilities

[File policies/services](../server/app/modules/files) enforce purpose/ownership/private visibility, declared and observed size, MIME/signature, session metadata and configured checksum checks. Staging PUT cannot overwrite the immutable final verified object. Conditional copy/read and final re-verification protect identity changes; an ETag is not a cryptographic content digest.

Avatar JPEG/PNG validation performs full image checks and bounds dimensions. Badge PNG/static SVG validation has a strict XML/element/attribute policy; uploaded SVG is not inserted as arbitrary DOM. Other document signature checks do not prove full PDF safety or authenticity.

Production private storage requires ClamAV. New files require a clean verdict for READY, and previously unscanned files must pass a scan before an authorized read. Development without a configured scanner still records **NOT_CONFIGURED**. Bucket lifecycle rules and quotas limit the impact of abandoned staging uploads. Existing signed download URLs remain valid until their expiry. See the [storage guide](../server/docs/storage.md).

Storage clients omit application cookies/bearer tokens, validate destinations and use only supplied signed headers. Keep URLs out of audit and logs. [Storage guide](../server/docs/storage.md), [object adapter](../server/app/integrations/object_storage).

## Logging and transactional reliability

Membership and consent reviewer details authorize the exact record using current routing, permissions and live assignments before loading a safe applicant profile. This includes pending applicants without expanding general directory access. Consent evidence retains its separate scope/private-download checks. Self-review is denied; locked versioned decisions reject stale membership snapshots, and the new consent UI submits an expected update timestamp. Rich reasons are bounded and sanitized server-side and again when rendered. See [membership review](MEMBERSHIP_REVIEW.md).

Onboarding mutations record actor/entity/state/action metadata, not full guardian records, passwords, tokens, signed URLs or evidence content. Credential-related request validation strips rejected input only on explicitly selected paths in [main.py](../server/app/main.py). Do not infer blanket redaction on every endpoint.

The audit API protects historical identities behind audit history access. Viewing includes export; retention management has a separate permission. The audit coverage matrix and retention operating procedures document the captured actions and remaining coverage gaps. Separate database logins can make the audit worker the only service able to write or expire the history. They are opt-in and need confirmation on each deployment. [Audit history and retention](AUDIT_LOGGING.md#restrict-audit-history-writes)

Email rendering rechecks current token/recipient/scope. SQL job leases, publication tokens, idempotency, quotas and retry handling reduce duplicates/failures. SMTP acceptance and retry recovery cannot guarantee inbox arrival or exactly-once email. Broker jobs carry IDs rather than credential bodies. [Notification guide](../server/docs/notifications.md).

Readiness checks PostgreSQL and configured private storage and scanning. Worker health and durable email queue metrics cover the Redis/Celery delivery path separately.

## Knowledge Base

`knowledge.read` and `knowledge.manage` protect every Knowledge Base route, and only administrators have them by default. Asking Vimo needs neither: the search returns published documents only, limited to the person's current roles, and checks both again before the text is used. Qdrant stores identifiers without text, so an outdated index cannot reveal a document. Saved answers are hidden when access to a source is lost.

Uploaded files pass the normal file checks. They are then read in a separate process with time, page and memory limits. Document text is untrusted data: it cannot grant permissions or confirm a change. In a test, Vimo ignored the instructions hidden in a document, but a language model gives no guarantee.

Correcting the text of a document needs `knowledge.manage` and is recorded in the audit log without the text. Corrected text passes the same separate reading process as a file. The editor shows HTML as plain text, loads no pictures and accepts only web, email and phone links.

**With an online AI provider, the sections that match a question are sent to that provider.** Add only information that may be shared this way. [How it works and its limits](KNOWLEDGE_BASE.md)

## Configuration and agent conduct

Use `.env.example` and Settings to understand names/defaults without copying real `.env` content. Generate/set secrets privately; documentation uses placeholders. Public frontend variables are embedded into browser bundles and must not contain secrets.

Before tests/migrations/cleanup, verify a disposable or explicitly approved target and the script's guards. Some tests open a local SMTP listener; storage/DB harnesses mutate records. Never expose actual connection URLs, bootstrap credentials or test environment files in generated artifacts.

For a future real Vimo backend, bind actor/context server-side, allowlist typed tools, reauthorize objects and resumptions, validate data/outputs, minimize private records, and require concrete approval for consequential writes. Retrieved documents are untrusted data. These are future requirements, not existing agent safeguards.

## Limitations to retain in status tracking

| Finding                                                                                 | Evidence / implication                                                                                 |
| --------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| No refresh-token family/reuse model                                                     | Rotation locks the session. A replaced token can fetch the same replacement for up to 60 seconds, then fails. Replay does not revoke the session, so do not claim token-family replay detection |
| Secure cookie is configurable                                                           | Production must set correctly; no blanket enforcement of true was observed                             |
| No app HTTPS redirect/TrustedHost policy observed                                       | Actual TLS/host/proxy posture is a deployment responsibility, not verified here                        |
| Partial audit and private cache isolation                                               | Existing differences need scoped investigation before standardization                                  |
| Managed email change does not explicitly reset verification in inspected update service | Investigate intended invalidation; this review does not establish a live exploit                       |
| Malware detection depends on the configured ClamAV service and signatures                | Keep signatures and scan limits current and test rejection on the deployed service                    |

Evidence for the managed-email observation: [management.py](../server/app/modules/users/services/management.py). Do not automatically fix any of these while handling an unrelated task; define requirements and tests first.

Directory avatars use short-lived private download URLs. User management checks `users.read` and managed-user scope; volunteer directories apply the same live volunteer scope as their records; coordinator directories require assignment-read permission and a coordinator assignment. Each request resolves the current owner attachment and validates file ownership and purpose before signing.

The Discover Events detail page shows up to three participant photos to viewers with event roster access. Other viewers see anonymous icons and the registration count. The preview only includes ready, current avatars from active accounts with confirmed registrations for that event.

Authenticator enrollment uses an encrypted TOTP secret and a password-confirmed,
short-lived setup. Login creates a five-minute, account-bound challenge before it
issues session credentials. A user-row lock serializes factor attempts, challenge
consumption, TOTP time-step replay checks and one-time recovery-code consumption.
Recovery codes use 128 bits of randomness and only their hashes are persisted.
Enabling or disabling the factor invalidates older bearer tokens and refresh
sessions. Password recovery and email verification do not bypass an enrolled
factor. Authenticator codes can be phished, so they do not provide the same
protection as phishing-resistant authenticators such as passkeys.
