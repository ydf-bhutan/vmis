# Auth HTTP and PostgreSQL integration

From repository root, start disposable PostgreSQL:

```sh
docker compose -f compose.test.yml up -d --wait postgres
```

From `server/`, configure and migrate only the guarded test target, then run (PowerShell):

```powershell
$env:TEST_DATABASE_URL = "postgresql+asyncpg://vmis_test:vmis_test@127.0.0.1:55432/vmis_test"
uv run python -m tests.support.migrate
uv run pytest tests/integration/auth -q
```

CI runs this auth folder in a separate job with PostgreSQL 17 and migrations. Missing test database configuration fails the database suite; it does not silently skip. See [fixture isolation and guards](../../README.md). Tests preserve real authentication dependencies, services, password hashing, repositories and SQL. Synthetic users and account links are persisted explicitly; ordinary commits remain inside an outer transaction rolled back after each test. No application database, email, object storage or workers are used.

| Suite                    | Scenarios                                                                                                                                                                                                                             |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `test_auth_sessions.py`  | Login cookies/envelopes and hashed session persistence, identity, invalid/inactive credentials, lockout/reset, refresh rotation/replay, expired/revoked sessions, logout, origin checks and request/bearer validation                 |
| `test_auth_passwords.py` | Invitation activation, one-time links, recovery invalidation, rejected links, authenticated password changes, all-device revocation, safe audit/outbox records, shared lockout and rollback after an injected real audit FK violation |
| `test_auth_http.py`      | Existing development/native-client HTTP smoke test with mocked login; can run without PostgreSQL                                                                                                                                      |

These tests use one session per case and verify sequential state changes. Concurrent refresh/password races require independent-connection tests in the concurrency suite. Browser cookie enforcement requires E2E.

After the run, stop the disposable services from repository root with `docker compose -f compose.test.yml down`.
