"""Server-generated request correlation and independent security failure evidence."""

import asyncio
import logging
import uuid

from starlette.requests import Request

from app.db.session import get_session_factory
from app.modules.audit.services.capture import capture
from app.modules.audit.services.snapshots import correlation

logger = logging.getLogger(__name__)

AUTH_ACTIONS = {
    "/api/v1/auth/forgot-password": "PASSWORD_RECOVERY",
    "/api/v1/auth/mfa/setup": "MFA_SETUP",
    "/api/v1/me/account/delete": "ACCOUNT_DELETION",
    "/api/v1/auth/login": "SIGN_IN",
    "/api/v1/auth/mfa/login": "SIGN_IN_MFA",
    "/api/v1/auth/change-password": "PASSWORD_CHANGE",
    "/api/v1/auth/set-password": "ACCOUNT_PASSWORD_SET",
    "/api/v1/auth/mfa/confirm": "MFA_ENABLE",
    "/api/v1/auth/mfa/disable": "MFA_DISABLE",
}


async def record_failure(request: Request, status: int, request_id: uuid.UUID) -> None:
    route = getattr(request.scope.get("route"), "path", None)
    if status == 429 and route is None:
        # Keep traffic refused by pre-routing admission away from PostgreSQL.
        return
    action = (
        AUTH_ACTIONS.get(route or request.url.path)
        if request.method == "POST"
        else None
    )
    entity_type = "authentication"
    identifier = getattr(request.state, "audit_actor_id", None)
    target_id = identifier or uuid.UUID(int=0)
    if action is None and route:
        if route.startswith("/api/v1/admin/audit-log-settings"):
            action, entity_type = "AUDIT_ACCESS", "audit_log_settings"
            target_id = uuid.UUID(int=1)
        elif route == "/api/v1/admin/audit-logs/export":
            action, entity_type = "AUDIT_ACCESS", "audit_log_export"
            target_id = uuid.UUID(int=1)
        elif route.startswith("/api/v1/admin/audit-logs"):
            action, entity_type = "AUDIT_ACCESS", "audit_log"
            try:
                target_id = uuid.UUID(str(request.path_params.get("identifier")))
            except ValueError:
                target_id = uuid.UUID(int=0)
        elif route in {
            "/api/v1/files/{file_id}/purge",
            "/api/v1/files/{file_id}",
        } and request.method in {"DELETE", "POST"}:
            action = "FILE_PURGED" if route.endswith("/purge") else "FILE_SOFT_DELETED"
            entity_type = "file"
            try:
                target_id = uuid.UUID(str(request.path_params["file_id"]))
            except (KeyError, ValueError):
                return
        elif "file_id" in request.path_params and any(
            part in route
            for part in ("download", "preview", "document", "consent", "evidence")
        ):
            action, entity_type = "FILE_ACCESS", "file"
            try:
                target_id = uuid.UUID(str(request.path_params["file_id"]))
            except ValueError:
                return
    if (
        action is None
        and status in {401, 403, 409}
        and route
        and request.method == "DELETE"
        and route.startswith("/api/v1/users/")
    ):
        action, entity_type = "ACCOUNT_DELETION", "user"
        try:
            target_id = uuid.UUID(str(request.path_params.get("user_id")))
        except ValueError:
            return
    if action is None:
        return
    try:
        async with asyncio.timeout(2), get_session_factory()() as db:
            # Do not attach identities to attempted targets at an authorization failure.
            await capture(
                db,
                actor_user_id=identifier,
                action=action,
                entity_type=entity_type,
                entity_id=target_id,
                target={},
                outcome="denied" if status in {401, 403, 404, 429} else "failed",
                reason_code=f"HTTP_{status}",
            )
            await db.commit()
    except Exception:  # noqa: BLE001 - The security response must survive an audit-store outage.
        logger.error(
            "audit_failure_write_failed action=%s request_id=%s status=%d",
            action,
            request_id,
            status,
        )


async def audit_request(request: Request, call_next):
    request_id = uuid.uuid4()
    token = correlation.set(request_id)
    try:
        try:
            response = await call_next(request)
        except Exception:
            await record_failure(request, 500, request_id)
            raise
        if (
            response.status_code in {400, 401, 403, 404, 409, 429}
            or response.status_code >= 500
        ):
            await record_failure(request, response.status_code, request_id)
        response.headers["X-Request-ID"] = str(request_id)
        return response
    finally:
        correlation.reset(token)
