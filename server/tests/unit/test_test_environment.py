import pytest

from tests.support.environment import validate_test_database_url


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+asyncpg://test:test@127.0.0.1:55432/vmis_test",
        "postgresql+asyncpg://test:test@postgres/vmis_test_worker_1",
    ],
)
def test_disposable_database_guard_accepts_explicit_local_targets(url):
    assert validate_test_database_url(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+asyncpg://test:test@127.0.0.1/vmis",
        "postgresql+asyncpg://test:test@remote.example/vmis_test",
        "postgresql+asyncpg://test:test@127.0.0.1/production_test",
        "postgresql+asyncpg://test:test@127.0.0.1/vmis_test?host=remote.example",
        "sqlite:///vmis_test",
    ],
)
def test_disposable_database_guard_rejects_unsafe_targets(url):
    with pytest.raises(ValueError):
        validate_test_database_url(url)
