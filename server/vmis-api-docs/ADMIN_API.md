# VMIS Admin API integration guide

This guide documents the implemented API under `/api/v1`. Protected requests use
`Authorization: Bearer <access_token>`. Successful responses use the envelope
`{"success": true, "message": "...", "data": ...}`. List responses also have a
`meta` pagination object.

## Implementation audit

| Capability | Status | Method and route | Required permission | Body |
| --- | --- | --- | --- | --- |
| List roles | WORKING | `GET /roles` | `roles.read` | None |
| Get role | WORKING | `GET /roles/{role_id}` | `roles.read` | None |
| List permissions | WORKING | `GET /permissions` | `permissions.read` | None |
| Create role | WORKING | `POST /roles` | `roles.create` | `RoleCreate` |
| Update role and permissions | WORKING | `PUT /roles/{role_id}` | `roles.update` + `permissions.update` | `RoleUpdate` |
| Replace role permissions | WORKING | `PUT /roles/{role_id}/permissions` | `permissions.update` | `RolePermissionsUpdate` |
| Activate/deactivate role | WORKING | `PATCH /roles/{role_id}/status` | `roles.update` | `{"is_active":true}` |
| Delete role | WORKING | `DELETE /roles/{role_id}` | `roles.delete` | None |
| List users | WORKING | `GET /users` | `users.read` | None |
| Get user | WORKING | `GET /users/{user_id}` | `users.read` | None |
| Create/invite user | WORKING | `POST /users` | `users.create` + `roles.assign` | `ManagedUserCreate` |
| Update user/profile/role | WORKING | `PUT /users/{user_id}` | `users.update` + `roles.assign` | `ManagedUserUpdate` |
| Activate user | WORKING | `POST /users/{user_id}/activate` | `users.activate` | None |
| Deactivate user | WORKING | `POST /users/{user_id}/deactivate` | `users.deactivate` | None |
| Resend invitation | WORKING | `POST /users/{user_id}/resend-invitation` | `users.resend_invitation` | None |
| Send recovery link | WORKING | `POST /users/{user_id}/recovery-link` | `users.send_recovery_link` | None |
| Manage volunteer terms | WORKING | `GET/POST /volunteer-terms`, `GET/PUT /volunteer-terms/{term_id}` | `volunteer_terms.read/create/update` | See Bruno folder |
| Change volunteer term status | WORKING | `PATCH /volunteer-terms/{term_id}/status` | `volunteer_terms.deactivate` | `{"is_active":true}` |
| Delete volunteer term | WORKING | `DELETE /volunteer-terms/{term_id}` | `volunteer_terms.delete` | None |
| Manage resource categories | WORKING | `GET/POST /resource-categories`, `GET/PUT /resource-categories/{category_id}` | `resource_categories.read/create/update` | See Bruno folder |
| Change resource category status | WORKING | `PATCH /resource-categories/{category_id}/status` | `resource_categories.deactivate` | `{"is_active":true}` |
| Delete resource category | WORKING | `DELETE /resource-categories/{category_id}` | `resource_categories.delete` | None |
| Manage SDGs | WORKING | `GET/POST /sdgs`, `GET/PUT /sdgs/{sdg_id}` | `sdgs.read/create/update` | See Bruno folder |
| Change SDG status | WORKING | `PATCH /sdgs/{sdg_id}/status` | `sdgs.deactivate` | `{"is_active":true}` |
| Delete SDG | WORKING | `DELETE /sdgs/{sdg_id}` | `sdgs.delete` | None |
| Manage organization types | WORKING | `GET/POST /organization-types`, `GET/PUT /organization-types/{type_id}` | `organization_types.read/create/update` | See Bruno folder |
| Change organization type status | WORKING | `PATCH /organization-types/{type_id}/status` | `organization_types.deactivate` | `{"is_active":true}` |
| Delete organization type | WORKING | `DELETE /organization-types/{type_id}` | `organization_types.delete` | None |

Activation, deactivation, invitation resend, and recovery use distinct endpoints
so each operation can enforce its own permission.

The three email-dependent APIs are implemented and pass isolated tests. The live
configured SMTP connection, STARTTLS negotiation, and authentication were
successfully verified on 2026-10-04 without sending a message. Delivery failures
are logged by the server and return `503` while the database transaction is
rolled back.

All protected endpoints return `401` for a missing/invalid bearer token and `403`
when the authenticated active user lacks the named permission. Request-schema and
UUID parsing failures return FastAPI's `422` validation response.

## Common response shapes

Paginated responses have this exact shape:

```json
{
  "success": true,
  "message": "Roles retrieved successfully",
  "data": [],
  "meta": {
    "page": 1,
    "page_size": 20,
    "total_items": 0,
    "total_pages": 0,
    "has_next": false,
    "has_previous": false
  }
}
```

A role in `data` has this shape:

```json
{
  "id": "9b56ab01-a46d-4ab6-9597-c5e7bba46f1a",
  "code": "SCHOOL_COORDINATOR_DEMO",
  "name": "School Coordinator Demo",
  "description": "Manages volunteers within a school",
  "is_system_role": false,
  "is_active": true,
  "assigned_user_count": 0,
  "permissions": ["users.read"]
}
```

A managed user has this shape; password hashes and account-action tokens are never
included:

```json
{
  "id": "4d2cf438-d669-4932-a266-49550d845720",
  "email": "vmis.invite.test@example.com",
  "status": "PENDING",
  "full_name": "Invite Tester",
  "cid": "10701001234",
  "date_of_birth": "2000-01-15",
  "gender": "FEMALE",
  "marital_status": "SINGLE",
  "phone": "+97517123456",
  "qualification": "College Degree/Diploma",
  "country": "Bhutan",
  "volunteer_term": "1 Year",
  "organization": "GCIT",
  "dzongkhag": "Sarpang",
  "gewog": "Samtenling",
  "village": "Samtenthang",
  "roles": [
    {
      "id": "9b56ab01-a46d-4ab6-9597-c5e7bba46f1a",
      "code": "COORDINATOR",
      "name": "Coordinator"
    }
  ],
  "email_verified_at": null,
  "last_login_at": null,
  "created_at": "2026-09-30T10:00:00Z",
  "updated_at": "2026-09-30T10:00:00Z"
}
```

## Roles and permissions

### List roles

- Method: `GET`
- Endpoint: `/api/v1/roles?page=1&page_size=20`
- Permission: `roles.read`
- Query: `page` is at least 1; `page_size` is 1 through 100.
- Success: `200`, paginated role response shown above.
- Other applicable errors: `401`, `403`, `422`.

### Get role

- Method: `GET`
- Endpoint: `/api/v1/roles/{role_id}`
- Permission: `roles.read`
- Success: `200`, standard envelope containing one role.
- Other applicable errors: `401`, `403`, `404` (`Role not found`), `422`.

### List permissions

- Method: `GET`
- Endpoint: `/api/v1/permissions?page=1&page_size=100`
- Permission: `permissions.read`
- Query: `page` is at least 1; `page_size` is 1 through 100.
- Success: `200`, paginated response. Each permission contains `id`, `code`,
  `name`, `description`, and `created_at`.
- Other applicable errors: `401`, `403`, `422`.

### Create role

- Method: `POST`
- Endpoint: `/api/v1/roles`
- Permission: `roles.create`
- Header: `Content-Type: application/json`

```json
{
  "code": "SCHOOL_COORDINATOR_DEMO",
  "name": "School Coordinator Demo",
  "description": "Manages volunteers within a school",
  "permission_ids": ["{{permission_id}}"]
}
```

`code` is trimmed, uppercased, 2-100 characters, begins with a letter, and then
uses only letters, numbers, and underscores. `name` is required and cannot be
blank. Permission IDs must be unique and must exist. Success is `201` with a
standard envelope containing the new role. Applicable errors are `401`, `403`,
`409` for duplicate code/name, and `422` for validation or an unknown permission.

### Update role and permissions

- Method: `PUT`
- Endpoint: `/api/v1/roles/{role_id}`
- Permission: `roles.update`
- Header: `Content-Type: application/json`

```json
{
  "name": "Senior School Coordinator",
  "description": "Manages and reviews school volunteers",
  "permission_ids": ["{{permission_id}}"]
}
```

`permission_ids` is the complete desired set. Adding an ID assigns it; omitting a
currently assigned ID removes it. An empty array removes every permission.
Success is `200` with the updated role. Applicable errors are `401`, `403`, `404`,
`409` for a duplicate name, and `422` for validation or an unknown permission.

### Delete role

- Method: `DELETE`
- Endpoint: `/api/v1/roles/{role_id}`
- Permission: `roles.delete`
- Role: active `ADMIN` assignment
- Body: None
- Success: `200` with `data: null`.

Only custom roles can be deleted. System roles return `409`, as do custom roles
that are still assigned to users. Reassign those users before deleting the role.
Other applicable errors are `401`, `403`, `404`, and `422` for an invalid UUID.

Permissions are system-defined. The API intentionally has no permission create,
update, or delete endpoints. Administrators list permissions with
`permissions.read`, then assign or remove their IDs through Create Role or Update
Role. The permission catalog itself is maintained by migrations and seeders.

Roles are reusable definitions, not user slots. There is no limit on how many
users may share a role: the same Coordinator role can be assigned to 20 users and
the same Volunteer role to 200 users. Role and permission list endpoints are
paginated; clients must follow `meta.has_next` when more than 100 records exist.

## User management

### List users

- Method: `GET`
- Endpoint: `/api/v1/users`
- Permission: `users.read`
- Success: `200`, paginated managed-user response.

Query parameters:

| Name | Default | Allowed/behavior |
| --- | --- | --- |
| `page` | `1` | Integer at least 1 |
| `page_size` | `20` | Integer from 1 through 100 |
| `search` | omitted | Case-insensitive partial match on email, full name, or CID |
| `status` | omitted | `PENDING`, `ACTIVE`, `SUSPENDED`, or `DEACTIVATED` |
| `role_id` | omitted | Exact role UUID |
| `sort_by` | `created_at` | `created_at`, `email`, or `status` |
| `sort_order` | `desc` | `asc` or `desc` |

Applicable errors are `401`, `403`, and `422` for invalid query values.

### Get user

- Method: `GET`
- Endpoint: `/api/v1/users/{user_id}`
- Permission: `users.read`
- Success: `200`, standard envelope containing one managed user.
- Other applicable errors: `401`, `403`, `404` (`User not found`), `422`.

### Create and invite user

- Method: `POST`
- Endpoint: `/api/v1/users`
- Permission: `users.create`
- Header: `Content-Type: application/json`

```json
{
  "email": "vmis.invite.test@example.com",
  "full_name": "Invite Tester",
  "cid": "10701001234",
  "date_of_birth": "2000-01-15",
  "gender": "FEMALE",
  "marital_status": "SINGLE",
  "phone": "+97517123456",
  "qualification": "College Degree/Diploma",
  "country": "Bhutan",
  "volunteer_term": "1 Year",
  "organization": "GCIT",
  "dzongkhag": "Sarpang",
  "gewog": "Samtenling",
  "village": "Samtenthang",
  "role_id": "{{role_id}}"
}
```

The role must exist and be active. The account is created as `PENDING`, a random
unusable password hash is stored, one role is assigned, a secure 48-byte URL-safe
token is generated, only its SHA-256 hash is stored, and the raw token is sent by
SMTP. Database changes roll back if email delivery fails. Success is `201` with
the managed user; no token is returned. Applicable errors are `401`, `403`, `409`
for duplicate email/CID, `422` for input or role validation, and `503` when
email is unconfigured or delivery fails.

The required administration-form fields are `full_name`, `email`, `phone`,
`date_of_birth`, `gender`, `marital_status`, `country`, `volunteer_term`,
`dzongkhag`, `gewog`, `village`, and `role_id`. CID, qualification, and
organization are optional. Username is generated internally and reason for
joining is not collected during invitation. Activation-link state and last
login are server-managed display values, not create fields.

### Update user

- Method: `PUT`
- Endpoint: `/api/v1/users/{user_id}`
- Permission: `users.update`
- Body: the complete Create User JSON body shown above.

This full update saves identity/profile fields and replaces the administration
form's role selection. The selected role remains reusable by other users. Status,
last login, email verification, and invitation-link state are not editable here.
Success is `200`. Applicable errors are `401`, `403`, `404`, `409` for an email
or CID used by another user, and `422` for validation or an invalid role.

### Activate user

- Method: `POST`
- Endpoint: `/api/v1/users/{user_id}/activate`
- Permission: `users.activate`
- Body: none
- Success: `200`, standard envelope containing the updated managed user.
- Other applicable errors: `401`, `403`, `404`, `422`.

### Deactivate user

- Method: `POST`
- Endpoint: `/api/v1/users/{user_id}/deactivate`
- Permission: `users.deactivate`
- Body: none
- Success: `200`. The user record/profile/roles remain; active refresh sessions
  are revoked.
- Other applicable errors: `401`, `403`, `404`, `409` when deactivating oneself,
  and `422`.

### Resend invitation / send recovery link

- Method: `POST`
- Invitation endpoint: `/api/v1/users/{user_id}/resend-invitation` (`users.resend_invitation`)
- Recovery endpoint: `/api/v1/users/{user_id}/recovery-link` (`users.send_recovery_link`)
- Body: none.
- For `PENDING`, response `data.purpose` is `INVITATION`.
- For `ACTIVE` or `SUSPENDED`, response `data.purpose` is `RECOVERY`.
- Outstanding unused invitation/recovery tokens for the user are invalidated,
  and a fresh expiring token is sent by SMTP.
- Success: `200`:

```json
{
  "success": true,
  "message": "Account access link sent successfully",
  "data": {
    "purpose": "INVITATION",
    "sent_to": "vmis.invite.test@example.com"
  }
}
```

Applicable errors are `401`, `403`, `404`, `409` for a deactivated account, and
`503` for email configuration/delivery failure. The token is never returned.

### Consume invitation or recovery token

This supporting public endpoint completes both email flows.

- Method: `POST`
- Endpoint: `/api/v1/auth/set-password`
- Authentication: none.
- Body:

```json
{
  "token": "token-from-the-email-query-string",
  "password": "replace-with-a-unique-password-of-at-least-12-characters"
}
```

Success is `200` with `data: null`. An invitation activates and verifies the
pending account. Recovery preserves account status. Either token is marked used,
and active refresh sessions are revoked. An invalid, expired, or reused token
returns `400`; schema validation returns `422`.

## Exact Bruno test sequence

Select the `local dev` environment. Start the API at `http://localhost:8000`, run
migrations and the RBAC seeder first, and execute the existing `Auth / Login`
request. Enter the same `ADMIN_EMAIL` and `ADMIN_PASSWORD` values configured in
your private `.env`; the after-response script stores `access_token` as a Bruno
runtime variable. Never copy SMTP credentials into Bruno.

For every protected request below use:

```text
AUTH: Bearer {{access_token}}
ACCEPT HEADER: application/json
```

### 1. List permissions

```text
METHOD: GET
URL: {{base_url}}/permissions?page=1&page_size=100
BODY: none
EXPECTED STATUS: 200
EXPECTED RESULT: data contains seeded permissions; meta describes the page
```

Copy the `id` of the desired permission (for example the row whose code is
`users.read`) into the environment variable `permission_id`.

### 2. Create role

```text
METHOD: POST
URL: {{base_url}}/roles
HEADERS: Content-Type: application/json; Accept: application/json
BODY:
{
  "code": "SCHOOL_COORDINATOR_DEMO",
  "name": "School Coordinator Demo",
  "description": "Manages volunteers within a school",
  "permission_ids": ["{{permission_id}}"]
}
EXPECTED STATUS: 201
EXPECTED RESULT: data.code is SCHOOL_COORDINATOR_DEMO and data.permissions contains the selected permission code
```

Repeat unchanged to verify `409`. Replace `permission_id` temporarily with
`00000000-0000-0000-0000-000000000000` to verify `422`, then restore it.

### 3. List roles and get role

```text
METHOD: GET
URL: {{base_url}}/roles?page=1&page_size=20
BODY: none
EXPECTED STATUS: 200
EXPECTED RESULT: find SCHOOL_COORDINATOR_DEMO in data
```

Copy that row's `id` into `role_id`, then run:

```text
METHOD: GET
URL: {{base_url}}/roles/{{role_id}}
BODY: none
EXPECTED STATUS: 200
EXPECTED RESULT: one role with its assigned permission codes
```

Use `00000000-0000-0000-0000-000000000000` as `role_id` to verify `404`.

### 4. Update role and permissions

```text
METHOD: PUT
URL: {{base_url}}/roles/{{role_id}}
HEADERS: Content-Type: application/json; Accept: application/json
BODY:
{
  "name": "Senior School Coordinator",
  "description": "Manages and reviews school volunteers",
  "permission_ids": ["{{permission_id}}"]
}
EXPECTED STATUS: 200
EXPECTED RESULT: changed fields persist and data.permissions exactly matches the submitted selection
```

Submit `"permission_ids": []` to verify deselection/removal, then submit the
selected IDs again to restore them.

### 5. Create user and receive invitation

Before sending, replace the example email in the Bruno request with a test inbox
you can actually read. Keep the rest of the values exactly as below and ensure
`role_id` refers to an active role.

```text
METHOD: POST
URL: {{base_url}}/users
HEADERS: Content-Type: application/json; Accept: application/json
BODY:
{
  "email": "YOUR_REAL_TEST_INBOX",
  "full_name": "Invite Tester",
  "cid": "10701001234",
  "date_of_birth": "2000-01-15",
  "gender": "FEMALE",
  "marital_status": "SINGLE",
  "phone": "+97517123456",
  "qualification": "College Degree/Diploma",
  "country": "Bhutan",
  "volunteer_term": "1 Year",
  "organization": "GCIT",
  "dzongkhag": "Sarpang",
  "gewog": "Samtenling",
  "village": "Samtenthang",
  "role_id": "{{role_id}}"
}
EXPECTED STATUS: 201
EXPECTED RESULT: PENDING user returned and invitation email received; no token appears in JSON
```

Repeat unchanged to verify `409`. Use the all-zero UUID as `role_id` to verify
`422`. After successful creation, copy `data.id` into `user_id`.

### 6. List and get users

```text
METHOD: GET
URL: {{base_url}}/users?page=1&page_size=20&search=vmis.invite.test&status=PENDING&sort_by=created_at&sort_order=desc
BODY: none
EXPECTED STATUS: 200
EXPECTED RESULT: the created user appears and no password/token field is present

METHOD: GET
URL: {{base_url}}/users/{{user_id}}
BODY: none
EXPECTED STATUS: 200
EXPECTED RESULT: the created user, profile, status, and role are returned
```

Use the all-zero UUID as `user_id` to verify `404`, then restore the real value.

Run **Update User** with the same complete body, change `full_name` or another
profile field, and expect `200` with the updated value. This confirms the User
Details **Save Changes** integration before testing account actions.

### 7. Resend invitation

Run this while the user is still `PENDING`:

```text
METHOD: POST
URL: {{base_url}}/users/{{user_id}}/resend-invitation
BODY: none
EXPECTED STATUS: 200
EXPECTED RESULT: data.purpose is INVITATION, a new email arrives, and no token appears in JSON
```

The earlier link is now unusable. Copy the token query value from the newest
email into the `Auth / Set Password` request to verify it succeeds once; sending
the same request again must return `400`.

### 8. Activate and deactivate

```text
METHOD: POST
URL: {{base_url}}/users/{{user_id}}/activate
HEADERS: Accept: application/json
BODY: none
EXPECTED STATUS: 200
EXPECTED RESULT: data.status is ACTIVE

METHOD: POST
URL: {{base_url}}/users/{{user_id}}/deactivate
HEADERS: Accept: application/json
BODY: none
EXPECTED STATUS: 200
EXPECTED RESULT: data.status is DEACTIVATED and all other user data remains
```

Run Activate User once more before testing recovery.

### 9. Send recovery link

Run the recovery endpoint for the now-`ACTIVE` user:

```text
METHOD: POST
URL: {{base_url}}/users/{{user_id}}/recovery-link
BODY: none
EXPECTED STATUS: 200
EXPECTED RESULT: data.purpose is RECOVERY, a recovery email arrives, and no token appears in JSON
```

Use the newest email token with `POST {{base_url}}/auth/set-password`. It succeeds
once with a password of 12-128 characters. A reused, random, or expired token
returns `400`. Deactivate the user and call the recovery endpoint to verify
`409`, then reactivate it if the test account should remain usable.

To verify authentication, omit the Authorization header and expect `401`. To
verify authorization, log in as an active user without the endpoint's required
permission and expect `403`.

### 10. Volunteer terms

Run the requests in the `volunteer terms` Bruno folder in sequence. `Create
Volunteer Term` stores `data.id` as `volunteer_term_id` automatically.

```text
POST {{base_url}}/volunteer-terms
BODY: {"name":"One-Year Volunteer Term","description":"Approved one-year term.","duration_years":1}
EXPECTED STATUS: 201

GET {{base_url}}/volunteer-terms?page=1&page_size=20&search=One-Year&is_active=true&sort_by=name&sort_order=asc
EXPECTED STATUS: 200

PUT {{base_url}}/volunteer-terms/{{volunteer_term_id}}
BODY: {"name":"Updated One-Year Volunteer Term","description":"Updated term.","duration_years":1}
EXPECTED STATUS: 200

PATCH {{base_url}}/volunteer-terms/{{volunteer_term_id}}/status
BODY: {"is_active":false}
EXPECTED STATUS: 200
```

### 11. Resource categories

Run the requests in the `resource categories` Bruno folder in sequence. `Create
Resource Category` stores `data.id` as `resource_category_id` automatically.

```text
POST {{base_url}}/resource-categories
BODY: {"name":"Policies & Guidelines","description":"Official policies and standards."}
EXPECTED STATUS: 201

GET {{base_url}}/resource-categories?page=1&page_size=20&search=Policies&is_active=true&sort_by=name&sort_order=asc
EXPECTED STATUS: 200

PUT {{base_url}}/resource-categories/{{resource_category_id}}
BODY: {"name":"Updated Policies & Guidelines","description":"Updated policies and standards."}
EXPECTED STATUS: 200

PATCH {{base_url}}/resource-categories/{{resource_category_id}}/status
BODY: {"is_active":false}
EXPECTED STATUS: 200
```

### 12. SDGs

Run the requests in the `sdgs` Bruno folder in sequence. `Create SDG` stores
`data.id` as `sdg_id` automatically. If `number` is omitted, the API assigns the
next available positive SDG number.

```text
POST {{base_url}}/sdgs
BODY: {"name":"Affordable and Clean Energy","description":"Ensure access to affordable, reliable, sustainable, and modern energy for all."}
EXPECTED STATUS: 201

GET {{base_url}}/sdgs?page=1&page_size=20&search=Energy&is_active=true&sort_by=number&sort_order=asc
EXPECTED STATUS: 200

PUT {{base_url}}/sdgs/{{sdg_id}}
BODY: {"name":"Affordable and Clean Energy","description":"Ensure access to affordable, reliable, sustainable, and modern energy for everyone.","is_active":true}
EXPECTED STATUS: 200

PATCH {{base_url}}/sdgs/{{sdg_id}}/status
BODY: {"is_active":false}
EXPECTED STATUS: 200
```

### 13. Organization Types

Apply migrations, log in as an admin, then run the `organization types` Bruno
folder. Create stores the new UUID as `organization_type_id`. Names are required,
trimmed, case-insensitively unique, and limited to 120 characters. Description
is optional plain text with a 1,500-character limit. Numbers are generated by the
database and cannot be supplied or changed through the API.

```text
GET {{base_url}}/organization-types?page=1&page_size=20&search=&is_active=true&sort_by=number&sort_order=asc
EXPECTED STATUS: 200

POST {{base_url}}/organization-types
BODY: {"name":"Community Organization","description":"Community volunteer groups."}
EXPECTED STATUS: 201

GET {{base_url}}/organization-types/{{organization_type_id}}
EXPECTED STATUS: 200

PUT {{base_url}}/organization-types/{{organization_type_id}}
BODY: {"name":"Community Organization","description":"Updated description.","is_active":true}
EXPECTED STATUS: 200

PATCH {{base_url}}/organization-types/{{organization_type_id}}/status
BODY: {"is_active":false}
EXPECTED STATUS: 200

DELETE {{base_url}}/organization-types/{{organization_type_id}}
EXPECTED STATUS: 200
```

All endpoints require a bearer token and their corresponding
`organization_types.*` permission. Invalid bodies return 422, duplicate names
return 409, and missing UUID records return 404. PUT requires a name and replaces
the description; omitting description clears it. Omitting is_active preserves
the existing status.

## Email configuration and safety

The application now reads the existing `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`,
`SMTP_PASSWORD`, `FROM_EMAIL`, and `FRONTEND_URL` values. Port 465 uses implicit
TLS; other ports use STARTTLS. The password is held as Pydantic `SecretStr` and is
not written to responses, logs, Bruno, this document, or `.env.example`.
`server/.env` is ignored by the repository's `.gitignore`.
