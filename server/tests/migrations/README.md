# Migration tests

Graph and mocked migration-compatibility tests live here (`migration` marker). Derive the current head from Alembic rather than pinning yesterday's revision. Actual migration execution must use a separately validated disposable `vmis_test_<run>` target; never run downgrade/round trips on an application database. See [database guide](../../../docs/DATABASE.md). Passing the graph/mocked tests does not establish that real database upgrades have been executed.
