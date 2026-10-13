# Testing and validation

## Existing verification layers

| Layer                         | Evidence / behaviour                                                                                                                           |
| ----------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| Client static checks          | Package scripts for TypeScript, ESLint, Prettier and Next build; no integrated `test` script or React Testing Library runner                   |
| Client contracts              | `client/scripts/verify-locations.cjs`, `verify-management.cjs` use Node assertions/API stubs; management has a browser mode                    |
| Client browser fixtures       | Checked-in scripts for Vimo, catalogs, badge rules, management, guests, registration, account/avatar, notifications, deletion and record pages |
| Backend unit/schema/adapter   | pytest/pytest-asyncio; authentication, validation, policy/config, Stubber/fake storage and management contracts                                |
| PostgreSQL/API integration    | ASGITransport with overridden sessions/storage, disposable DB transactions/savepoints                                                          |
| Concurrency                   | Independent sessions/commits for approval, upload, deletion and queue races; explicit cleanup                                                  |
| Optional external integration | Real private storage, SMTP/worker harnesses and live browser/API flows need guarded configuration                                              |

[Backend tests](../server/tests), [client scripts](../client/scripts), [pytest config](../server/pyproject.toml). A static inventory found 44 `test_*.py` modules (46 Python files including two support files) and 310 `test_*` definitions; parameterization/skip/config changes actual collection. These are inventory counts, not passed-test counts.

## Safe environment first

[conftest.py](../server/tests/conftest.py) uses `setdefault` for synthetic DATABASE_URL/JWT/APP_ENV; it **does not replace inherited real values**. Isolate process configuration before any pytest import. `TEST_DATABASE_URL` must select a migrated disposable database; tests assert test/validation naming and some harnesses additionally enforce local hosts/exact names. Guard strength is not uniform.

Review the selected tests/scripts before running. Do not activate real email/storage/workers merely for repository analysis. The full pytest suite includes a local TLS SMTP listener even without the live-storage opt-in; it is not strictly a no-I/O unit command.

## Commands and expected prerequisites

From `client/`:

```sh
pnpm typecheck
pnpm exec eslint <changed-files>
pnpm exec prettier --check <changed-files>
pnpm build
node scripts/verify-locations.cjs
node scripts/verify-management.cjs
node scripts/verify-assistant.cjs
```

The location and management commands above run contract/static checks by default; management's optional `--browser` mode adds a browser scenario with its own prerequisites. The Vimo script uses controlled account/API fixtures and verifies UI/motion/navigation, not a model or live backend. It depends on ignored local Playwright installation at `server/tmp/registration-browser/node_modules/playwright` and Windows Chrome. Other scripts have their own paths/overrides; there is no universal portable browser-test setup declared by the package manifest.

After isolated test configuration, from `server/`, a focused selection is:

```sh
uv run pytest tests/test_auth_security.py tests/test_file_validation.py tests/test_object_storage.py -q
```

These files validate auth/schema/adapter behavior without a configured live object provider. The broader suite command is:

```sh
uv run pytest tests -q
```

It requires reviewing DB/external/local-listener prerequisites and skips; it is not evidence of full coverage when integrations skip. DB tests need current migrations, seed geography/reference data when required, and `TEST_DATABASE_URL`. Never run migration/fixture cleanup against the application database.

## Relevant suites by change

| Change                        | Existing evidence to extend                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| ----------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Auth/account                  | [auth security](../server/tests/test_auth_security.py), [account actions](../server/tests/test_account_actions.py), [account settings](../server/tests/test_account_settings_integration.py)                                                                                                                                                                                                                                                                                            |
| Registration/onboarding/scope | [registration](../server/tests/test_registration_integration.py), [onboarding](../server/tests/test_onboarding_integration.py), [policy](../server/tests/test_onboarding_policies.py), [concurrency](../server/tests/test_onboarding_concurrency.py)                                                                                                                                                                                                                                    |
| Dashboard profile/area scope  | [dashboard registration](../server/tests/test_dashboard_registration_integration.py)                                                                                                                                                                                                                                                                                                                                                                                                    |
| User deletion                 | [integration](../server/tests/test_user_deletion_integration.py), [concurrency](../server/tests/test_user_deletion_concurrency.py)                                                                                                                                                                                                                                                                                                                                                      |
| Geography                     | [schema](../server/tests/test_location_schemas.py), [integration](../server/tests/test_locations_integration.py), [delete concurrency](../server/tests/test_location_deletion_concurrency.py)                                                                                                                                                                                                                                                                                           |
| Catalogs/RBAC                 | [catalog contracts](../server/tests/test_resource_management.py), [resource library unit](../server/tests/test_resources.py) and [integration](../server/tests/test_resources_integration.py), [role management](../server/tests/test_role_management.py), [permissions](../server/tests/test_permission_management.py), [named catalogs](../server/tests/test_event_skill_catalogs_integration.py), [registration catalogs](../server/tests/test_registration_catalogs_integration.py) |
| Recognition artwork           | [badge schemas](../server/tests/test_badge_rules.py), [badge integration](../server/tests/test_badge_rules_integration.py)                                                                                                                                                                                                                                                                                                                                                              |
| Files/email/notifications     | Files, object-storage, email, notification and concurrency files under [tests](../server/tests); read each fixture/opt-in before choosing                                                                                                                                                                                                                                                                                                                                               |

Frontend fixtures, backend mocked integration and real provider tests are distinct evidence. An HTTP 200 and no overflow do not prove API state transitions or hydration/error-free rendering.

## Harnesses requiring special care

- `test_storage_live.py` requires RUN_STORAGE_INTEGRATION_TESTS=true and a dedicated configured private integration prefix; it writes/deletes real objects.
- `scripts/prepare_location_test_db.py` creates a local validation DB and writes an ignored credential-bearing file.
- `scripts/verify_*_migrations.py` execute upgrade/downgrade/check operations; inspect target guards and current downgrade refusal conditions.
- `scripts/validate_merge_migrations.py` assumes the historical 0012 head and creates test databases/Git archives; not current turnkey validation at 0025.
- `scripts/verify_notification_celery.py` uses isolated real API/worker/broker activity and synthetic data; not a read-only lint check.
- Live registration/management scripts need their isolated validation API and test database, unlike ordinary controlled browser fixtures.

## Reporting and documentation-only checks

Report command, environment layer, pass/fail/skip and important limits. Existing implementation reports remain dated historical claims. Do not say tests pass merely because files exist.

For this documentation task, validation is limited to source/config inventories, local CLI version output, Markdown links/fences/tables, import/discovery compatibility, generated-block preservation and Git scope checks. No app test/build, migration, live DB, storage, broker or SMTP suite was executed. Documentation commands are source-verified examples, not execution claims.
