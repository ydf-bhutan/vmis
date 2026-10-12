# GNH, SDG, and Focus Areas integration report

## Delivered

- Added authenticated, paginated CRUD and status APIs for `/api/v1/gnh-pillars`, `/api/v1/sdgs`, and `/api/v1/focus-areas`.
- Added catalog-specific read, create, update, deactivate, and delete permissions. Migration `20261009_0023` grants them to the existing `ADMIN` role and `seed_rbac` synchronizes permission metadata.
- Kept each catalog's model, schemas, service, and router in its dedicated backend module; shared implementation helpers remain in `app/shared`.
- Connected all three dashboard catalogs to authenticated requests and TanStack Query, including list filters, pagination, create/edit forms, status changes, delete confirmation, cache invalidation, and permission-gated actions.
- Updated the Bruno collection documentation and the local API reference with authentication and role-permission setup.

## ERD and UI alignment

The GNH Pillars, SDG, and Focus Areas API contracts omit internal `code` and `goal_number` fields. Existing database columns remain internal and unchanged. Forms send a name and optional plain-text description, with the server enforcing the current 120-character name and 1,500-character description limits. The Focus Areas screen manages the `focus_areas` table. The ERD has no separate focus-area-type catalog. Event join tables are not included.

## Setup

From `server/`, apply the migration and synchronize RBAC:

```powershell
uv run alembic upgrade head
uv run python -m app.seeders.seed_rbac
```

Authenticate through `/api/v1/auth/login` and use an account assigned the catalog permissions. The `ADMIN` role receives all five permissions per catalog from the migration.

## Verification

The source check reported no type errors in the three catalog pages or their shared modules. The full client source check still reports two unrelated existing errors: `MoreVertical` is not exported by the installed `lucide-react` version in `features/badges/pages/badge-rules-page.tsx` and `features/catalog-management/pages/catalog-list-page.tsx`. The default check also reads a malformed generated `.next/dev/types/validator.ts`. No automated tests or database migration were run.


