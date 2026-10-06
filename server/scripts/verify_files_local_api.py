"""Start a temporary TCP API and verify auth/RBAC/health/OpenAPI on a local disposable DB."""

import asyncio
import os
import secrets
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path

import httpx
from sqlalchemy import delete, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import get_settings
from app.db.models import register_models
from app.modules.files.models import File
from app.modules.users.models import User


def main() -> None:
    settings = get_settings()
    database = make_url(settings.database_url)
    if database.host not in {"localhost", "127.0.0.1"} or not any(
        word in (database.database or "") for word in ("test", "validation")
    ):
        raise SystemExit("Use a local disposable validation/test database only")
    register_models()
    suffix = uuid.uuid4().hex[:12]
    email, username = f"files-qa-{suffix}@example.com", f"files-qa-{suffix}"
    password = secrets.token_urlsafe(24)
    environment = os.environ.copy()
    environment.update(
        STORAGE_ENABLED="false",
        EMAIL_WORKER_IN_APP="false",
        ADMIN_EMAIL=email,
        ADMIN_USERNAME=username,
        ADMIN_PASSWORD=password,
        ADMIN_FIRST_NAME="Storage",
        ADMIN_LAST_NAME="Validation",
        REFRESH_COOKIE_SECURE="false",
        APP_ENV="test",
    )
    directory = Path("tmp/files-verification")
    directory.mkdir(parents=True, exist_ok=True)
    process = None
    try:
        for _ in range(2):
            seed = subprocess.run(
                [sys.executable, "-m", "app.seeders.seed_rbac"],
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            if seed.returncode:
                raise RuntimeError(
                    "Disposable RBAC seed failed; credentials were not printed"
                )
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        with (directory / "api.log").open("w", encoding="utf-8") as log:
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                    "--log-level",
                    "warning",
                ],
                env=environment,
                stdout=log,
                stderr=log,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            base = f"http://127.0.0.1:{port}"
            with httpx.Client(base_url=base, timeout=10, trust_env=False) as client:
                for _ in range(100):
                    if process.poll() is not None:
                        raise RuntimeError(
                            "Temporary API failed to start; inspect tmp/files-verification/api.log"
                        )
                    try:
                        response = client.get("/health/live")
                        if response.status_code == 200:
                            break
                    except httpx.ConnectError:
                        pass
                    time.sleep(0.1)
                else:
                    raise RuntimeError("Temporary API startup timed out")
                readiness = client.get("/health/ready")
                assert readiness.status_code == 200
                assert readiness.json()["data"] == {
                    "database": "healthy",
                    "storage": "disabled",
                    "files_enabled": False,
                }
                schema = client.get("/openapi.json").json()
                assert (
                    "/api/v1/files/multipart/{upload_session_id}/complete"
                    in schema["paths"]
                )
                assert "/api/v1/me/onboarding-status" in schema["paths"]
                assert (
                    "/api/v1/admin/coordinator-applications/{application_id}/approve"
                    in schema["paths"]
                )
                assert len(
                    {
                        op["operationId"]
                        for operations in schema["paths"].values()
                        for op in operations.values()
                    }
                ) == sum(len(operations) for operations in schema["paths"].values())
                types = client.get("/api/v1/organization-types")
                assert types.status_code == 200 and len(types.json()["data"]) == 6
                login = client.post(
                    "/api/v1/auth/login",
                    json={"email": email, "password": password},
                    headers={"Origin": base},
                )
                assert login.status_code == 200
                token = login.json()["data"]["access_token"]
                assert "refresh_token" not in login.text
                assert client.cookies.get("vmis_refresh")
                headers = {"Authorization": "Bearer " + token}
                onboarding = client.get("/api/v1/me/onboarding-status", headers=headers)
                assert onboarding.status_code == 200
                assert onboarding.headers["cache-control"] == "no-store"
                assert (
                    onboarding.json()["data"]["volunteer"]["eligible_for_participation"]
                    is False
                )
                assert (
                    client.get(
                        "/api/v1/admin/coordinator-applications", headers=headers
                    ).status_code
                    == 200
                )
                assert (
                    client.get(
                        "/api/v1/admin/emails/stats", headers=headers
                    ).status_code
                    == 200
                )
                assert (
                    client.get("/api/v1/admin/emails", headers=headers).status_code
                    == 200
                )
                assert client.get("/api/v1/admin/emails/stats").status_code == 401
                assert client.get("/api/v1/me/onboarding-status").status_code == 401
                me = client.get("/api/v1/auth/me", headers=headers)
                assert {
                    "files.upload",
                    "files.view_own",
                    "files.delete_own",
                    "files.view_all",
                    "files.manage",
                } <= set(me.json()["data"]["permissions"])
                assert client.get("/api/v1/files", headers=headers).status_code == 200
                assert client.get("/api/v1/files").status_code == 401
                assert (
                    client.get(
                        "/api/v1/files/storage/health", headers=headers
                    ).status_code
                    == 503
                )
                request = {
                    "filename": "file.pdf",
                    "content_type": "application/pdf",
                    "size_bytes": 10,
                    "purpose": "GENERAL_PRIVATE_DOCUMENT",
                }
                assert (
                    client.post(
                        "/api/v1/files/uploads", json=request, headers=headers
                    ).status_code
                    == 503
                )
                refresh = client.post("/api/v1/auth/refresh", headers={"Origin": base})
                assert refresh.status_code == 200
                assert (
                    client.post(
                        "/api/v1/auth/logout", headers={"Origin": base}
                    ).status_code
                    == 200
                )
                assert not client.cookies.get("vmis_refresh")
        if process:
            process.terminate()
            process.wait(timeout=10)
            process = None
        logs = (directory / "api.log").read_text(encoding="utf-8")
        assert (
            password not in logs and token not in logs and "X-Amz-Signature" not in logs
        )
        print(
            "Temporary TCP API passed liveness, DB readiness, OpenAPI, onboarding status, public organization types, Admin coordinator applications, anonymous denial, login/refresh/logout and file permission checks; disabled-storage operations returned 503 safely. RBAC seed ran twice; logs contain no test password/token/signed URL."
        )
    finally:
        if process:
            process.terminate()
            process.wait(timeout=10)

        async def cleanup():
            engine = create_async_engine(settings.database_url)
            async with AsyncSession(engine) as db:
                await db.execute(
                    delete(User).where(User.email == email, User.username == username)
                )
                duplicates = await db.scalar(
                    select(func.count()).select_from(
                        select(File.bucket, File.object_key)
                        .group_by(File.bucket, File.object_key)
                        .having(func.count() > 1)
                        .subquery()
                    )
                )
                assert duplicates == 0
                await db.commit()
            await engine.dispose()

        asyncio.run(cleanup())


if __name__ == "__main__":
    main()
