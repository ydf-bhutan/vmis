from app.main import app


def test_permission_router_has_no_mutating_endpoints() -> None:
    permission_paths = {
        path: operations
        for path, operations in app.openapi()["paths"].items()
        if path.startswith("/api/v1/permissions")
    }

    assert set(permission_paths) == {
        "/api/v1/permissions",
        "/api/v1/permissions/grouped",
    }
    assert all(set(operations) == {"get"} for operations in permission_paths.values())
