# User account deletion

Administrators can delete an account using the trash button in **Dashboard → User Accounts**, or **Delete User** on its details page. The shadcn confirmation dialog requires the account's email and a reason of 3–1,000 characters. Cancel sends no request; a failed request preserves the inputs for retry.

## Viewing deletion reasons

Open **Dashboard → Audit Logs**, select **User deletions**, and search by the deleted user's name, email, record ID, or reason. The list shows the reason, affected account, acting administrator, and timestamp. Open an event for the full **Deletion reason** and recorded changes. The deletion success notification also offers **View audit logs** to authorized readers.

The list and details now read persisted backend records; they do not use demo data. Reasons from earlier deletions made through the deletion API are already available. Access requires `audit_logs.read`, granted to `ADMIN` by migration `20261007_0015`. Only grant this permission to trusted audit readers: it provides system-wide audit visibility. These endpoints are read-only:

- `GET /api/v1/admin/audit-logs` supports server pagination, literal text search, and an action filter.
- `GET /api/v1/admin/audit-logs/{id}` returns one retained event.

**Export Page (CSV)** exports the current page of filtered results, including the reason. CSV cells are escaped and protected against spreadsheet formula execution. Audit records represent committed actions; unsuccessful requests do not create a successful audit event.

## Retention and access

This is retained (soft) deletion. The account is marked `DEACTIVATED` with `deleted_at`, `deleted_by_user_id`, and `deletion_reason`. It disappears from managed users, volunteers, and coordinator directories. Profiles, memberships, applications, consent records, files, role history, and audit references remain in the database.

Event drafts are private to their creator, so deletion removes the account's drafts in the same transaction, each with an `event`/`DELETED` audit entry (`reason: creator_account_deleted`). A draft another coordinator co-manages is kept for them. Submitted, published and finished events are retained.

Existing access tokens fail the account-status check. Refresh sessions are revoked; invitation/recovery tokens and email-verification tokens are consumed. Pending or leased email jobs for the account are cancelled. An email already being sent cannot be recalled.

Deletion and credential revocation commit in the same transaction as the audit log and workflow outbox entry. Failure rolls back every change. Ordered user-row locks serialize competing deletion requests; retries return success without another audit event. There is no restore API, and the database rejects reactivating a deleted account.

After revision `20261030_0051`, a deleted account's email and username can be used to register a new volunteer or applicant account. The original identity values and history remain on the deleted UUID. Registration creates a new UUID with a new password, unverified email and only the requested registration role; it does not restore old sessions, files, memberships, approvals or roles. Login selects only accounts that have not been deleted. Pending, suspended and deactivated accounts that have not been deleted still reserve their identifiers. CID is not collected by public registration, and its uniqueness spans every profile, including retained ones. Deletion therefore clears the retained profile's CID and CID status, so the person can save the same CID on a new account. Revision `20261217_0159` does the same for accounts deleted earlier. Issued certificates keep their own keyed CID hash, so verifying an old certificate by CID still works.

The migration replaces global email/username uniqueness with case-insensitive partial unique indexes for `deleted_at IS NULL`; existing deleted accounts are covered without rewriting history. Apply it before using the updated registration code. Downgrade refuses shared retained identifiers rather than deleting or renaming account history.

## Authorization and safeguards

- `users.delete` is required on the server and controls frontend visibility. Migration `20261007_0014` grants it to the system `ADMIN` role; other roles need an explicit grant.
- Permissions and the acting account are checked again after acquiring row locks. Existing administrative-area scope rules apply.
- Self-deletion and accounts with an `ADMIN` role assignment are rejected. Remove the administrator role through the existing role-management workflow before deleting another administrator's account.
- Active organization or administrative-area coordinator assignments must be ended first. Ended assignments remain as history.
- Management reads, updates, activation, and invitation/recovery requests treat deleted accounts as unavailable.

## API

`DELETE /api/v1/users/{user_id}` requires an authenticated bearer token and JSON:

```json
{
  "confirmation_email": "volunteer@example.com",
  "reason": "Duplicate account reviewed by administrator"
}
```

| Response | Meaning |
| --- | --- |
| `204` | Deleted, or an authorized retry with matching confirmation; empty body |
| `401` | Missing/invalid authentication or acting account unavailable |
| `403` | Required permission or live administrative-area assignment missing |
| `404` | Unknown target or target outside the actor's scope |
| `409` | Self/admin protection or active coordinator assignment |
| `422` | Invalid body, invalid reason, or mismatched confirmation email |

The router, input schema, repository filtering, and transaction service live in the existing `users` module layers. Migration downgrade refuses to discard deletion metadata when deleted accounts exist.

## Validation

Verified on 2026-10-07:

- Audit visibility follow-up: 16 audit/deletion/concurrency integration tests passed. Live browser checks verified searching and filtering retained deletion events, full reason and actor/account details, CSV export, permission denial, and mobile layouts. The client production build, typecheck, and focused lint passed; migration `20261007_0015` was applied and the model/schema comparison and disposable migration round trip passed.

- 92 backend tests across deletion, user management, authentication, registration, and onboarding, using a migrated disposable PostgreSQL database. Coverage includes retained relationships, token revocation, scope restrictions, retry/concurrency, database reactivation protection, and audit-failure rollback.
- Browser checks using synthetic accounts in a disposable API: list/details deletion, typed-email confirmation, cancellation, request-failure retry, self/admin protection, permission visibility, revoked access, and no document overflow at 360px.
- Client typecheck, focused ESLint, production build, focused server Ruff, and migration/model comparison passed.
- Migration upgrade/downgrade/upgrade passed in a local disposable database. Downgrade with deleted accounts was verified to fail safely while retaining revision `20261007_0014`.

Run backend integration tests with `TEST_DATABASE_URL` pointing to a migrated disposable database:

```powershell
uv run pytest tests/test_user_deletion_integration.py tests/test_user_deletion_concurrency.py tests/test_user_management.py tests/test_auth_security.py tests/test_registration_integration.py tests/test_onboarding_integration.py -q
```

For a migration round trip, configure a local disposable database without deleted accounts and run `uv run python -m scripts.verify_user_deletion_migrations`. Never run a downgrade against an application database containing deleted accounts. The browser verifier `client/scripts/verify-user-deletion.cjs` uses the explicit disposable registration validation helper on port 8031.
