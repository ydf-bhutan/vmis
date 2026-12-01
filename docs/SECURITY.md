# Security and reliability boundaries

This guide records implemented safeguards and source-visible limitations. It is not a penetration test, compliance finding or production-readiness certification. No real credentials, personal records, providers or production systems were accessed in the documentation review.

## Identity and browser/API boundary

Account administration rejects programme fields. Private portfolio reads require owner profile permission or the relevant staff directory permission and current scope; `users.read` alone is insufficient. Owner writes cannot select another user, grant roles or set review status. See [portfolio authorization](PORTFOLIOS.md#administration-and-authorization).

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

## Authorization, ownership and confidentiality

See the [permission model and route review](PERMISSIONS.md) for friendly task choices, API policy coverage, frontend gates and rollout/testing boundaries.

- Database-derived permissions, active roles/expiry and live target assignments matter. Custom roles can have grants; a role label or UI gate alone is insufficient.
- Domain reads and actions must preserve object scope. Coordinator directory visibility and managed-user area scope differ; see [business rules](BUSINESS_RULES.md).
- Guardian consent data and file downloads require dedicated owner/reviewer checks. Authorized volunteer detail still contains personal DOB/phone/address; it is not public/non-sensitive data.
- Domain document URLs authorize the exact attached file; broad file visibility does not permit attaching someone else's evidence.
- User deletion retains history and identity data. It is not privacy erasure or anonymization. Requirements for erasure/retention remain an owner decision.
- Review state and policy must be rechecked inside the mutation, including concurrent requests. Audit/outbox failure must not leave a partial approval/file promotion.

## File trust and presigned capabilities

[File policies/services](../server/app/modules/files) enforce purpose/ownership/private visibility, declared and observed size, MIME/signature, session metadata and configured checksum checks. Staging PUT cannot overwrite the immutable final verified object. Conditional copy/read and final re-verification protect identity changes; an ETag is not a cryptographic content digest.

Avatar JPEG/PNG validation performs full image checks and bounds dimensions. Badge PNG/static SVG validation has a strict XML/element/attribute policy; uploaded SVG is not inserted as arbitrary DOM. Other document signature checks do not prove full PDF safety or authenticity.

Production private storage requires ClamAV. New files require a clean verdict for READY, and previously unscanned files must pass a scan before an authorized read. Development without a configured scanner still records **NOT_CONFIGURED**. Bucket lifecycle rules and quotas limit the impact of abandoned staging uploads. Existing signed download URLs remain valid until their expiry. See the [storage guide](../server/docs/storage.md).

Storage clients omit application cookies/bearer tokens, validate destinations and use only supplied signed headers. Keep URLs out of audit and logs. [Storage guide](../server/docs/storage.md), [object adapter](../server/app/integrations/object_storage).

## Logging and transactional reliability

Membership and consent reviewer details authorize the exact record using current routing, permissions and live assignments before loading a safe applicant profile. This includes pending applicants without expanding general directory access. Consent evidence retains its separate scope/private-download checks. Self-review is denied; locked versioned decisions reject stale membership snapshots, and the new consent UI submits an expected update timestamp. Rich reasons are bounded and sanitized server-side and again when rendered. See [membership review](MEMBERSHIP_REVIEW.md).

Onboarding mutations record actor/entity/state/action metadata, not full guardian records, passwords, tokens, signed URLs or evidence content. Credential-related request validation strips rejected input only on explicitly selected paths in [main.py](../server/app/main.py). Do not infer blanket redaction on every endpoint.

Audit coverage exists for defined onboarding, password/avatar, deletion and file operations. Older managed-user/role/catalog mutations are not all uniformly audited. History/outbox are durable but not proof of comprehensive audit coverage.

Email rendering rechecks current token/recipient/scope. SQL job leases, publication tokens, idempotency, quotas and retry handling reduce duplicates/failures. SMTP acceptance and retry recovery cannot guarantee inbox arrival or exactly-once email. Broker jobs carry IDs rather than credential bodies. [Notification guide](../server/docs/notifications.md).

Readiness checks DB and configured private storage; it does not validate Redis/Celery/SMTP delivery. SSE stream caps are per API process, not a distributed global limit.

## Configuration and agent conduct

Use `.env.example` and Settings to understand names/defaults without copying real `.env` content. Generate/set secrets privately; documentation uses placeholders. Public frontend variables are embedded into browser bundles and must not contain secrets.

Before tests/migrations/cleanup, verify a disposable or explicitly approved target and the script's guards. Some tests open a local SMTP listener; storage/DB harnesses mutate records. Never expose actual connection URLs, bootstrap credentials or test environment files in generated artifacts.

For a future real Vimo backend, bind actor/context server-side, allowlist typed tools, reauthorize objects and resumptions, validate data/outputs, minimize private records, and require concrete approval for consequential writes. Retrieved documents are untrusted data. These are future requirements, not existing agent safeguards.

## Limitations to retain in status tracking

| Finding                                                                                 | Evidence / implication                                                                                 |
| --------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| No shared global/IP rate limiter found                                                  | Specific login lockout, verification cooldown and sender quota do not establish broad abuse prevention |
| No refresh-token family/reuse model                                                     | Rotation locking exists; do not claim token-family replay detection                                    |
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
