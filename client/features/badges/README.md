# Badge and milestone rule management

Routes: `/dashboard/badge-rules`, `/dashboard/badge-rules/new`, and `/dashboard/badge-rules/{ruleId}/edit`. The dashboard shell and sidebar share existing navigation and permissions. Pages use installed shadcn/Base UI controls, TanStack Query, Zod, the shared authenticated API client, plain-text descriptions, and the shared responsive Choice component.

The list requests one 10-row page at a time, debounces search by 350 ms, and filters status, recipients, measurement and award method on the backend. Queries include the account ID, use cancellation signals, and stop retries for definitive authorization/validation errors. Status switches are server-confirmed; failed deletes preserve their confirmation; failed saves preserve values and reuse the same verified temporary artwork ID for retry.

The form follows the supplied mockup and adds optional expiry. Datetimes are shown in Bhutan time and converted to timezone-aware API values. Thresholds are numeric with unit-specific help. Reviewed achievements have no numeric threshold and use manual awards. Recipient/measurement compatibility is enforced on client, server and database. The add form omits status and relies on the backend's Active default; effective and expiry dates share one row on wider screens. Status controls remain in the list/edit pages. Editing sends is_active only when the user explicitly changes status and has the separate permission, preserving concurrent status updates during ordinary field edits. Status changes still commit atomically with fields/artwork.

Artwork uses the private Files single/multipart workflow with purpose `BADGE_ARTWORK`. Static PNG and WebP files must fully decode within the raster dimension limits. SVG uses defusedxml and a static-vector allowlist that rejects active content and external resources. The form previews selected files as images from local object URLs. The rules table and edit form display verified artwork from short-lived private URLs. SVG markup is never inserted into the DOM. Storage uploads omit API authorization and cookies, reject unsafe URL schemes, and include SHA-256. Failed uploads are aborted or deleted where permitted, and temporary-file cleanup remains available.

Backend code lives in the resources module with separate `recognition_levels` and `recognition_rules` models, shared constrained types, schemas, repositories, services and routes. The flat management DTO combines one level and one rule. Their UUIDs and the immutable generated code have distinct purposes. Promotion, replacement/retirement, status changes and CRUD commit transactionally. Foreign-key references block deletion and restore all state. Domain image access authorizes only the exact artwork attached to a rule without granting generic private-file access.

See [API contracts and Bruno requests](../../../server/vmis-api-docs/badge%20rules/README.md). Migration `20261008_0020` creates both tables and grants five management permissions to ADMIN; the RBAC seeder includes the same grants. Run `uv sync` for the new XML parser. Existing private storage configuration supplies upload/signing credentials.

The verified service-hours ledger awards eligible automatic volunteer-hour badges. Enable **Award a certificate when earned** to create an entitlement when a volunteer earns the badge. The setting defaults to off and applies to future awards. Volunteers download issued certificates in Service Progress.

## Verification

Frontend: `pnpm typecheck`, focused ESLint/Prettier, and `pnpm build`. Browser fixtures: `node scripts/verify-badges.cjs`, using the existing Playwright at `server/tmp/registration-browser/node_modules` and Chrome. `BADGE_TEST_WEB` selects the local frontend origin. Screenshots are ignored artifacts under `server/tmp/badge-browser/`. Checks cover list/new/edit at 320/768/1440, overflow, filters/pagination, compatibility controls, upload payloads and retry reuse, failure recovery, edits/deletion, and read-only access. Browser API/storage/auth responses are controlled fixtures.

Backend, from `server/`, with `TEST_DATABASE_URL` pointing to a migrated, disposable PostgreSQL test database seeded with Countries/Bhutan geography:

```powershell
.venv\Scripts\python.exe -m pytest tests/test_badge_rules.py tests/test_badge_rules_integration.py tests/test_avatars_integration.py tests/test_files_integration.py -q -p no:cacheprovider
```

Integration tests use real PostgreSQL/FastAPI, roll back an outer transaction, and inject object storage through the existing Protocol test double. Tests cover SVG/PNG safety, threshold/date contracts, CRUD, authentication/permission boundaries, atomic file promotion/retirement, scoped image access, foreign-key deletion conflicts, and avatar/file regression behavior. Cleanup regressions require a clean disposable database because their totals include all expired file fixtures.

For a migration round trip, set process-local `DATABASE_URL` to an empty local test/validation database and run `python -m scripts.verify_badge_migration`. It rejects populated badge tables and unrelated later migrations before downgrade. Do not use the application database.
