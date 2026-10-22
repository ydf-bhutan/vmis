from app.main import app


def test_resource_mutation_routes_are_registered() -> None:
    paths = app.openapi()["paths"]

    assert {"put", "delete"} <= set(paths["/api/v1/volunteer-terms/{term_id}"])
    assert "patch" in paths["/api/v1/volunteer-terms/{term_id}/status"]
    assert {"put", "delete"} <= set(paths["/api/v1/resource-categories/{category_id}"])
    assert "patch" in paths["/api/v1/resource-categories/{category_id}/status"]
