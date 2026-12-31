# Account settings

`/dashboard/settings` is the signed-in account's Profile tab; `/dashboard/settings/security` opens Security. `/dashboard/profile` redirects to settings. Both tabs sit inside the existing dashboard AuthGate and are accessible from the account menu and header avatar. “Account Settings” leaves room for future account preferences without exposing placeholder features.

The profile follows the supplied reference with an identity card and personal, contact, volunteer/account, and location cards. All values come from GET /api/v1/me/account. The account menu and header use GET /api/v1/auth/me full_name, with split-name and username fallbacks. Missing values have explicit empty states. Volunteer controls use the account's enrollment status; role and membership statuses remain read-only and pending membership stays visibly pending.

The full-page profile editor at `/dashboard/settings/edit` requires profile.read and profile.update. It saves only changed fields through PATCH /api/v1/me/profile, retains values on failure and confirms discarding unsaved edits from Back/Cancel. Unsaved edits also trigger the browser's reload/close confirmation. Qualification options come from public master-data APIs. Country/location controls reuse the location feature's lazy bounded selectors; Bhutan uses its configured hierarchy, changing country clears the old location, and other countries show current address. Sign-in email and account roles require existing administrator workflows.

The page uses the same 1,500px width cap and responsive padding as User Accounts. Profile and Security use the default installed shadcn Tabs, verified against the official base-nova registry. Editors compose installed shadcn Card/Button/Input/Label/Select/Textarea primitives in ordinary dashboard content. There are no account editor sheets.

Security uses POST /api/v1/auth/change-password with current/new passwords and client-side confirmation. Password fields remain in the form rather than a query/mutation cache, support accessible reveal controls, and are cleared after success. The API verifies current credentials, applies account lockout, atomically audits/revokes credentials and clears the refresh cookie. The frontend then clears its token and query cache and returns to login. Existing logout is available separately.

Own-account queries are isolated by signed-in user ID under the users cache family. Profile saves invalidate that family so names refresh in account navigation. API bindings, types, hooks, page composition and editable components live in separate feature folders. The UI uses the installed shadcn/Base UI components and existing shared API client; no new dependencies were added.

Backend contracts and runnable Bruno requests are in [Account settings API](../../../server/vmis-api-docs/account%20settings/README.md), with Change Password under auth. Browser validation uses `node scripts/verify-account.cjs` from client and controlled API fixtures, producing screenshots in the ignored server/tmp/account-browser directory. Backend integration tests use a migrated disposable PostgreSQL database with transactions rolled back; real accounts are not edited by browser fixtures.

## Username changes

The username editor checks `POST /api/v1/me/account/username-availability` after a 400 ms typing pause. It validates 3?100 ASCII letters/numbers/dots/underscores/hyphens with Zod, skips invalid/current names and IME composition, cancels obsolete requests, and keeps results keyed by account and normalized username. Availability results are advisory, cached in memory for 10 seconds, and never persisted. Invalid/taken names block saving; a lookup failure offers retry and permits the server to validate on save. A concurrent claim returns `USERNAME_TAKEN` and is displayed beside the field without discarding the input.

Security also offers owner-initiated retained account deletion via `POST /api/v1/me/account/delete`. The current password is verified with shared account lockout; active coordinator assignments end in the same transaction, including for administrator accounts. Access and credentials are revoked, while identity, profile and historical records remain. The client clears private state and returns to sign-in.

## Appearance

`/dashboard/settings/appearance` lets any signed-in account choose a light, dark or device-matched theme, a text size, reduced motion and seasonal effects (snow from December to February, petals from March to May, butterflies from June to August and leaves from September to November, which settle on cards and buttons, off by default; a person can also pick one season to see all year; code in `features/seasonal-effects`). Each choice applies immediately and saves the full set through `PUT /api/v1/me/appearance`; a failed save returns to the stored choice. Code lives in `features/appearance`.
