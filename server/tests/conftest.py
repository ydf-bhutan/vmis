"""Bootstrap synthetic settings before importing any application/test module."""

from pathlib import Path

import pytest

from tests.support.environment import configure_test_environment

configure_test_environment()


@pytest.fixture(scope="session", autouse=True)
def registered_models() -> None:
    # Resolve ORM relationships even when one service test runs in isolation.
    # This only imports model definitions; it never creates tables or connects.
    from app.db.models import register_models

    register_models()


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    suites = {
        "unit",
        "integration",
        "concurrency",
        "migrations",
        "providers",
        "contracts",
    }
    for item in items:
        parts = Path(item.path).relative_to(Path(__file__).parent).parts
        if parts[0] in suites:
            marker = {
                "migrations": "migration",
                "providers": "provider",
                "contracts": "contract",
            }.get(parts[0], parts[0])
            item.add_marker(getattr(pytest.mark, marker))
            database_fixtures = {
                "api",
                "files_api",
                "workflow",
                "mail",
                "deletion",
                "db_session",
                "api_client",
                "integration_engine",
                "test_database_url",
            }
            if parts[0] == "concurrency" or database_fixtures.intersection(
                item.fixturenames
            ):
                item.add_marker(pytest.mark.database)
