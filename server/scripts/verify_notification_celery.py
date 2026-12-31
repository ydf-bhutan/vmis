"""Real Redis/Celery + HTTP/PostgreSQL, using synthetic recipients and captured mail."""
import asyncio
from email import policy
from email.parser import BytesParser
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import uuid

import httpx
from sqlalchemy import delete, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

root = Path(__file__).resolve().parents[1]
source = make_url(root.joinpath(".locations-test.env").read_text(encoding="utf-8").strip().split("=", 1)[1])
assert source.host in {"localhost", "127.0.0.1"}
nonce = uuid.uuid4().hex[:10]
namespace = "vmis_qa_" + nonce
output = root / "tmp" / "notification-celery" / nonce
output.mkdir(parents=True, exist_ok=True)
env = {**os.environ, "DATABASE_URL": source.set(database="vmis_notifications_validation").render_as_string(hide_password=False), "APP_ENV": "test", "JWT_SECRET_KEY": "celery-validation-secret-at-least-32-characters", "EMAIL_ENABLED": "true", "EMAIL_SMTP_USERNAME": f"qa-{nonce}@example.com", "EMAIL_SMTP_PASSWORD": "synthetic-validation-only-password", "EMAIL_FROM_ADDRESS": "vmis@example.com", "EMAIL_RATE_PER_MINUTE": "100", "NOTIFICATION_NAMESPACE": namespace, "NOTIFICATIONS_WORKER_IN_APP": "false", "STORAGE_ENABLED": "false", "NOTIFICATION_CAPTURE_DIR": str(output)}
os.environ.update(env)

from app.core.config import get_settings
from app.integrations.celery import celery_app
from app.modules.auth.models import AccountActionToken
from app.modules.auth.services.account_link_tokens import token_for as account_token
from app.modules.auth.services.security import create_access_token, hash_refresh_token
from app.modules.emails.models import EmailJob, EmailSendReservation
from app.modules.emails.schemas.job import EmailEnqueue
from app.modules.emails.services.queue import EmailService
from app.modules.emails.services.quota import sender_scope
from app.modules.notifications.models import NotificationMessage, NotificationReceipt
from app.modules.onboarding.models import EmailVerification, WorkflowEvent
from app.modules.onboarding.services.common import now
from app.modules.onboarding.services.email_verification import token_for
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User, UserStatus
from app.db.models import register_models


async def main():
    register_models()
    settings = get_settings()
    engine = create_async_engine(settings.database_url)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    user_ids, event_ids, message_ids = [], [], []
    role_id = None
    processes, logs = [], []
    sock = socket.socket(); sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]; sock.close()
    base = f"http://127.0.0.1:{port}"
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        async with sessions() as db:
            users = [User(email=f"notification-{nonce}-{n}@example.com", username=f"notification-{nonce}-{n}", password_hash="synthetic-only", status=UserStatus.ACTIVE) for n in range(2)]
            role = Role(code=f"NOTIFICATION_QA_{nonce}", name="Synthetic notification validation")
            db.add_all([*users, role]); await db.flush()
            user_ids, role_id = [user.id for user in users], role.id
            for code in ("notifications.send", "notifications.manage"):
                permission = await db.scalar(select(Permission).where(Permission.code == code))
                db.add(RolePermission(role_id=role.id, permission_id=permission.id))
            db.add(UserRole(user_id=users[0].id, role_id=role.id))
            action_id, verification_id = uuid.uuid4(), uuid.uuid4()
            from datetime import timedelta
            db.add(AccountActionToken(id=action_id, user_id=users[1].id, token_hash=hash_refresh_token(account_token(action_id, settings)), purpose="RECOVERY", expires_at=now()+timedelta(hours=1)))
            db.add(EmailVerification(id=verification_id, user_id=users[0].id, email=users[0].email, token_hash=hash_refresh_token(token_for(verification_id, settings)), expires_at=now()+timedelta(hours=1)))
            event_ids = [uuid.uuid4(), uuid.uuid4()]
            db.add_all([WorkflowEvent(id=event_ids[0], topic="email.VERIFICATION_REQUESTED", recipient_user_id=users[0].id, payload={"verification_id":str(verification_id)}), WorkflowEvent(id=event_ids[1], topic="coordinator_application.APPROVED", recipient_user_id=users[0].id, payload={"entity_id":str(uuid.uuid4())})])
            await EmailService(db).enqueue(EmailEnqueue(recipient_email=users[1].email, recipient_user_id=users[1].id, template_name="ACCOUNT_ACTION", context={"token_id":str(action_id)}, idempotency_key=f"qa-account:{nonce}"))
            await db.commit()
        for name, args in (
            ("api", [sys.executable,"-m","uvicorn","app.main:app","--host","127.0.0.1","--port",str(port),"--log-level","warning","--timeout-graceful-shutdown","3"]),
            ("worker", [sys.executable,"-m","celery","-A","app.integrations.celery:celery_app","worker","--pool=solo","--concurrency=1","--loglevel=WARNING","--without-mingle","--without-gossip","--queues",f"{namespace}.notifications,{namespace}.email_critical,{namespace}.email","--include","scripts.notification_celery_capture","--hostname",f"qa-{nonce}@%h"]),
        ):
            log = output.joinpath(name+".log").open("w", encoding="utf-8"); logs.append(log)
            processes.append(subprocess.Popen(args, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT, creationflags=flags))
        headers = {"Authorization":"Bearer "+create_access_token(user_ids[0], settings)}
        async with httpx.AsyncClient(base_url=base, timeout=10) as client:
            for _ in range(50):
                try:
                    if (await client.get("/health/live")).status_code == 200: break
                except httpx.TransportError: pass
                await asyncio.sleep(0.2)
            for suffix, channels in (("both",["IN_APP","EMAIL"]),("inapp",["IN_APP"]),("email",["EMAIL"])):
                body = {"type":"validation.updated","category":"EVENT","title":"Notification integration check","body":"Synthetic in-app copy.","email_subject":"VMIS email integration check","email_body":"Synthetic email copy.","recipient_ids":[str(user_ids[0])],"channels":channels,"idempotency_key":f"qa-{nonce}-{suffix}"}
                response = await client.post("/api/v1/admin/notifications", json=body, headers=headers)
                assert response.status_code == 201, response.status_code
                message_ids.append(uuid.UUID(response.json()["data"]["message_id"]))
                duplicate = await client.post("/api/v1/admin/notifications", json=body, headers=headers)
                assert duplicate.json()["data"]["message_id"] == str(message_ids[-1])
            deadline = time.monotonic()+60
            while time.monotonic() < deadline:
                celery_app.send_task("vmis.notifications.tick")
                await asyncio.sleep(0.5)
                async with sessions() as db:
                    jobs = list(await db.scalars(select(EmailJob).where(EmailJob.recipient_user_id.in_(user_ids))))
                    if len(jobs) == 5 and all(job.status == "SENT" for job in jobs): break
            else:
                raise AssertionError("Live Celery deliveries did not finish; inspect ignored validation logs")
            response = await client.get("/api/v1/me/notifications", headers=headers)
            assert response.status_code == 200 and len(response.json()["data"]) == 3
            captures = list(output.glob("*.eml"))
            assert len(captures) == 5, "Duplicate or missing captured email"
            messages = [BytesParser(policy=policy.default).parsebytes(p.read_bytes()) for p in captures]
            assert all("Bhutan Youth Development Fund" in message.get_body(preferencelist=("html",)).get_content() for message in messages)
            assert any("Verify your VMIS email" in str(message["Subject"]) for message in messages)
            assert any("Reset your VMIS password" in str(message["Subject"]) for message in messages)
            output.joinpath("email-preview.html").write_text(messages[0].get_body(preferencelist=("html",)).get_content(), encoding="utf-8")
            async with client.stream("GET", "/api/v1/me/notifications/stream", headers=headers) as response:
                assert response.status_code == 200
                lines = response.aiter_lines()
                while await lines.__anext__() != "event: connected":
                    pass
                live = await client.post("/api/v1/admin/notifications", headers=headers, json={"type":"validation.realtime","title":"Realtime validation","body":"Synthetic live update.","recipient_ids":[str(user_ids[0])],"channels":["IN_APP"],"idempotency_key":f"qa-{nonce}-realtime"})
                assert live.status_code == 201
                message_ids.append(uuid.UUID(live.json()["data"]["message_id"]))
                celery_app.send_task("vmis.notifications.tick")
                async def received():
                    async for line in lines:
                        if line == "event: notifications.changed":
                            return True
                    return False
                assert await asyncio.wait_for(received(), 10)
            print("Live Celery/Redis/HTTP: 5 captured emails, 3 inbox updates, deduplicated channel combinations, verification/recovery/workflow templates passed")
            print("Authenticated SSE received a live Redis change signal after Celery dispatch")
        # Prove the one-command development lifecycle without any SMTP delivery.
        for process in processes:
            process.terminate()
            await asyncio.to_thread(process.wait, timeout=10)
        managed_env = {**env, "APP_ENV": "development", "EMAIL_ENABLED": "false", "NOTIFICATIONS_WORKER_IN_APP": "true", "NOTIFICATION_TEST_ALLOW_WORKER": "true"}
        log = output.joinpath("managed-api.log").open("w", encoding="utf-8")
        logs.append(log)
        processes.append(subprocess.Popen([sys.executable,"-m","uvicorn","app.main:app","--host","127.0.0.1","--port",str(port),"--log-level","warning","--timeout-graceful-shutdown","3"], cwd=root, env=managed_env, stdout=log, stderr=subprocess.STDOUT, creationflags=flags))
        async with httpx.AsyncClient(base_url=base, timeout=10) as client:
            for _ in range(60):
                try:
                    if (await client.get("/health/live")).status_code == 200: break
                except httpx.TransportError: pass
                await asyncio.sleep(0.2)
            async with client.stream("GET", "/api/v1/me/notifications/stream", headers=headers) as response:
                assert response.status_code == 200
                lines = response.aiter_lines()
                while await lines.__anext__() != "event: connected": pass
                live = await client.post("/api/v1/admin/notifications", headers=headers, json={"type":"validation.managed","title":"Managed worker validation","body":"Synthetic update without SMTP.","recipient_ids":[str(user_ids[0])],"channels":["IN_APP"],"idempotency_key":f"qa-{nonce}-managed"})
                assert live.status_code == 201
                message_ids.append(uuid.UUID(live.json()["data"]["message_id"]))
                async def managed_received():
                    async for line in lines:
                        if line == "event: notifications.changed": return True
                    return False
                assert await asyncio.wait_for(managed_received(), 20)
        print("API-managed Celery child and automatic reconciliation delivered a live inbox signal without a separate worker command")
    finally:
        for process in processes:
            if process.poll() is None: process.terminate()
        for process in processes:
            try: await asyncio.to_thread(process.wait, timeout=10)
            except subprocess.TimeoutExpired: process.kill(); await asyncio.to_thread(process.wait)
        for log in logs: log.close()
        async with sessions() as db:
            await db.execute(delete(NotificationReceipt).where(NotificationReceipt.user_id.in_(user_ids)))
            await db.execute(delete(NotificationMessage).where(NotificationMessage.id.in_(message_ids) | NotificationMessage.workflow_event_id.in_(event_ids)))
            await db.execute(delete(EmailJob).where(EmailJob.recipient_user_id.in_(user_ids)))
            await db.execute(delete(WorkflowEvent).where(WorkflowEvent.id.in_(event_ids)))
            await db.execute(delete(User).where(User.id.in_(user_ids)))
            if role_id: await db.execute(delete(Role).where(Role.id == role_id))
            await db.execute(delete(EmailSendReservation).where(EmailSendReservation.sender_scope == sender_scope(settings)))
            await db.commit()
        await engine.dispose()
        from redis.asyncio import Redis
        redis = Redis.from_url(settings.redis_url.get_secret_value())
        keys = [key async for key in redis.scan_iter(match=namespace+":*")]
        if keys: await redis.delete(*keys)
        await redis.aclose()


if __name__ == "__main__":
    asyncio.run(main())
