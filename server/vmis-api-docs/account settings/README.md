# Account settings API

The frontend route is **Account Settings** (`/dashboard/settings`), with **Profile** and **Security** (`/dashboard/settings/security`) tabs. Profile editing uses the full page `/dashboard/settings/edit`; volunteer preferences use `/dashboard/settings/volunteer`. `/dashboard/profile` redirects to settings. The name leaves room for future account preferences without adding unsupported controls now.

| Endpoint | Authorization | Purpose |
| --- | --- | --- |
| GET /api/v1/auth/me | Active authenticated account | Identity, split/full names, permissions for navigation. |
| GET /api/v1/me/account | Active authenticated account | Own summary, active roles, security timestamps; detailed profile/country/location/affiliation data requires profile.read. |
| PATCH /api/v1/me/profile | profile.update | Own personal and contact fields; catalog-backed qualification and country/location IDs. |
| PATCH /api/v1/me/volunteer-profile | Effective VOLUNTEER role | Own catalog-backed volunteer availability. |
| POST /api/v1/auth/change-password | Active bearer identity + current password | Change password and invalidate existing credentials. |
| GET /api/v1/me/avatar | Active authenticated account | Own expiring private image URL, or null. |
| PATCH /api/v1/me/avatar | profile.update and own-file access | Attach a verified owned USER_AVATAR upload. |
| DELETE /api/v1/me/avatar | profile.update | Remove own photo and schedule cleanup. |

Each request's Docs tab contains fields, null semantics, response contents, errors and side effects. None of these operations takes a target user ID. Profile.read/profile.update remain the established permission codes; no administrator capability is granted to ordinary users. ACTIVE/PENDING membership status is displayed unchanged, not inferred from a role.

Existing country, location, qualification, volunteer-term and membership foreign keys provide the relationships needed for the view. Avatar migration 20261008_0016 adds a files foreign key with SET NULL and an index to the existing user_profiles.profile_image_file_id; no new table is introduced. Install locked dependencies with uv sync and run alembic upgrade head before deployment. Location ancestry is read with the existing bounded recursive query and type metadata is fetched in one batch. Missing personal/volunteer records and unknown dates have explicit null/empty states.

Profile photos use the full page `/dashboard/settings/avatar`, installed shadcn input/avatar/confirmation components, local preview, retry and removal. The shared signed-image query updates profile, header and sidebar together and renews before expiry. See Set My Avatar for the complete upload contract and constraints.

Changing or resetting a password invalidates older access tokens in addition to refresh sessions. Newly issued access tokens bind to the observed password-change timestamp in a `pwd_changed_at` claim, which prevents a concurrent old-session refresh from issuing a usable token after a change. Fractional NumericDate issued-at times permit a new login in the same second; existing tokens without the version claim use the timestamp check. Every protected route uses the same active-account/credential-version check. Password reset and authenticated change follow the same user-before-credentials lock order. The authenticated password change also consumes outstanding invitation/recovery tokens and atomically emits a credential-free audit/outbox event. Authentication attempt counters and lockout use the existing user fields. Credential validation errors omit rejected input values so passwords are not echoed in API responses.
