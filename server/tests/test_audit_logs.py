import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

from app.main import app
from app.modules.audit_logs.routers.audit_logs import build_audit_log_response


def test_audit_log_routes_are_registered() -> None:
    paths = app.openapi()["paths"]

    assert {path for path in paths if path.startswith("/api/v1/audit-logs")} == {
        "/api/v1/audit-logs",
        "/api/v1/audit-logs/export",
        "/api/v1/audit-logs/{audit_log_id}",
    }


def test_audit_log_response_includes_actor_name_and_metadata() -> None:
    log_id = uuid.uuid4()
    actor_id = uuid.uuid4()
    occurred_at = datetime.now(UTC)
    log = SimpleNamespace(
        id=log_id,
        actor_user_id=actor_id,
        actor=SimpleNamespace(
            profile=SimpleNamespace(first_name="Karma", last_name="Wangmo")
        ),
        action="UPDATED_USER",
        module="User Management",
        target_type="USER",
        target_id=str(uuid.uuid4()),
        status="SUCCESS",
        before_data={"status": "PENDING"},
        after_data={"status": "ACTIVE"},
        metadata_json={"source": "admin"},
        occurred_at=occurred_at,
    )

    response = build_audit_log_response(log)

    assert response.id == log_id
    assert response.actor_name == "Karma Wangmo"
    assert response.metadata == {"source": "admin"}
    assert response.occurred_at == occurred_at
