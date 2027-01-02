import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from sqlalchemy import func, select, text, update

from app.modules.emails.models import EmailJob
from app.modules.emails.repositories.jobs import claim_one
from app.modules.emails.schemas.job import EmailEnqueue
from app.modules.emails.services.queue import EmailService
from app.modules.emails.services.template_accounts import SuppressedEmail
from app.modules.emails.services.templates import render
from app.modules.notifications.models import NotificationMessage, NotificationReceipt
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.notifications.services.cleanup import cleanup
from app.modules.notifications.services.dispatch import dispatch_batch
from app.modules.notifications.services.notifications import NotificationService
from app.modules.notifications.services.publisher import (
    publish_email_jobs,
    publish_signals,
)
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import now
from tests.support import email as emails
from tests.support import onboarding as flows

api, files_api, workflow, mail = (
    emails.api,
    emails.files_api,
    emails.workflow,
    emails.mail,
)

pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def notifications(mail):
    return mail


def payload(w, **values):
    return {
        "type": "event.updated",
        "category": "EVENT",
        "title": "Event update",
        "body": "A new date is available.",
        "recipient_ids": [str(w["users"]["volunteer"])],
        "idempotency_key": "integration-event",
        "action_path": "/dashboard",
        **values,
    }


@pytest.mark.parametrize(
    "channels,inapp,email",
    [(["IN_APP"], 1, 0), (["EMAIL"], 0, 1), (["IN_APP", "EMAIL"], 1, 1)],
)
async def test_channel_combinations_idempotency_and_cursor_inbox(
    notifications, channels, inapp, email
):
    w = notifications
    body = payload(w, channels=channels)
    first = await flows.call(w, "POST", "/admin/notifications", body, expected=201)
    again = await flows.call(w, "POST", "/admin/notifications", body, expected=201)
    assert first["message_id"] == again["message_id"]
    assert (
        await w["db"].scalar(select(func.count()).select_from(NotificationMessage)) == 1
    )
    assert (
        await w["db"].scalar(
            select(func.count())
            .select_from(EmailJob)
            .where(EmailJob.template_name == "NOTIFICATION")
        )
        == email
    )
    inbox = await flows.call(w, "GET", "/me/notifications", as_user="volunteer")
    assert len(inbox) == inapp
    assert (
        await flows.call(
            w, "GET", "/me/notifications/unread-count", as_user="volunteer"
        )
    )["count"] == inapp
    await flows.call(
        w,
        "POST",
        "/admin/notifications",
        {**body, "title": "Different content"},
        expected=409,
    )


async def test_owner_only_read_dismiss_preferences_and_admin_permissions(notifications):
    w = notifications
    await flows.call(w, "POST", "/admin/notifications", payload(w), expected=201)
    row = (await flows.call(w, "GET", "/me/notifications", as_user="volunteer"))[0]
    await flows.call(
        w,
        "PATCH",
        f"/me/notifications/{row['id']}/read",
        {"is_read": True},
        as_user="other_volunteer",
        expected=404,
    )
    await flows.call(
        w,
        "PATCH",
        f"/me/notifications/{row['id']}/read",
        {"is_read": True},
        as_user="volunteer",
    )
    assert (
        await flows.call(
            w, "GET", "/me/notifications/unread-count", as_user="volunteer"
        )
    )["count"] == 0
    await flows.call(
        w,
        "PATCH",
        f"/me/notifications/{row['id']}/read",
        {"is_read": False},
        as_user="volunteer",
    )
    await flows.call(w, "POST", "/me/notifications/read-all", as_user="volunteer")
    await flows.call(w, "DELETE", f"/me/notifications/{row['id']}", as_user="volunteer")
    assert await flows.call(w, "GET", "/me/notifications", as_user="volunteer") == []
    await flows.call(
        w, "POST", "/admin/notifications", payload(w), as_user="volunteer", expected=403
    )
    await flows.call(w, "GET", "/me/notifications", as_user="anonymous", expected=401)
    await flows.call(
        w,
        "PUT",
        "/me/notification-preferences/SYSTEM",
        {"in_app": False, "email": False},
        as_user="volunteer",
        expected=422,
    )


async def test_signals_combine_each_persons_news_once(notifications, monkeypatch):
    w = notifications
    both = [str(w["users"][name]) for name in ("volunteer", "other_volunteer")]
    for number, (category, people) in enumerate(
        [("EVENT", both), ("WORKFLOW", both[:1])]
    ):
        await flows.call(
            w,
            "POST",
            "/admin/notifications",
            payload(
                w,
                category=category,
                channels=["IN_APP"],
                recipient_ids=people,
                idempotency_key=f"signal-{number}",
            ),
            expected=201,
        )
    pipe = MagicMock(execute=AsyncMock())
    redis = MagicMock(aclose=AsyncMock())
    redis.pipeline.return_value = pipe
    monkeypatch.setattr(
        "app.modules.notifications.services.publisher.Redis.from_url",
        lambda *a, **k: redis,
    )
    assert await publish_signals(w["sessions"], w["settings"]) == 3
    sent = {
        call.args[0].rpartition(":")[2]: call.args[1]
        for call in pipe.publish.call_args_list
    }
    assert sent == {
        both[0]: '{"account":true,"spread":40}',
        both[1]: '{"account":false,"spread":40}',
    }
    assert pipe.publish.call_count == 2
    assert await publish_signals(w["sessions"], w["settings"]) == 0


async def test_mark_all_read_leaves_later_arrivals_unread(notifications):
    w, db = notifications, notifications["db"]
    for title in ("Seen", "Arrived later"):
        await flows.call(
            w,
            "POST",
            "/admin/notifications",
            payload(w, title=title, channels=["IN_APP"], idempotency_key=title),
            expected=201,
        )
    seen_at = now() - timedelta(hours=1)
    await db.execute(
        update(NotificationReceipt)
        .where(
            NotificationReceipt.message_id.in_(
                select(NotificationMessage.id).where(
                    NotificationMessage.title == "Seen"
                )
            )
        )
        .values(created_at=seen_at)
    )
    await db.commit()

    async def read_all(body, **options):
        return await flows.call(
            w,
            "POST",
            "/me/notifications/read-all",
            body,
            as_user="volunteer",
            **options,
        )

    inbox = await flows.call(w, "GET", "/me/notifications", as_user="volunteer")
    # Uses the time exactly as the inbox returned it.
    assert await read_all({"up_to": inbox[-1]["created_at"]}) == {"updated": 1}
    inbox = await flows.call(w, "GET", "/me/notifications", as_user="volunteer")
    assert {row["title"]: row["read_at"] is not None for row in inbox} == {
        "Seen": True,
        "Arrived later": False,
    }
    await read_all({"up_to": "2026-12-30T10:00:00"}, expected=422)
    assert await read_all(None) == {"updated": 1}


async def test_preferences_and_late_email_suppression(notifications):
    w = notifications
    await flows.call(
        w,
        "PUT",
        "/me/notification-preferences/EVENT",
        {"in_app": True, "email": False},
        as_user="volunteer",
    )
    result = await flows.call(
        w, "POST", "/admin/notifications", payload(w), expected=201
    )
    assert result["in_app"] == 1 and result["email"] == 0
    await flows.call(
        w,
        "PUT",
        "/me/notification-preferences/EVENT",
        {"in_app": False, "email": True},
        as_user="volunteer",
    )
    result = await flows.call(
        w,
        "POST",
        "/admin/notifications",
        payload(w, idempotency_key="second"),
        expected=201,
    )
    assert result["in_app"] == 0 and result["email"] == 1
    job = await w["db"].scalar(
        select(EmailJob).where(EmailJob.template_name == "NOTIFICATION")
    )
    message = await render(w["db"], job, w["settings"])
    assert "Event update" in str(message["Subject"])
    assert (
        "Bhutan Youth Development Fund"
        in message.get_body(preferencelist=("html",)).get_content()
    )
    await flows.call(
        w,
        "PUT",
        "/me/notification-preferences/EVENT",
        {"in_app": True, "email": False},
        as_user="volunteer",
    )
    with pytest.raises(SuppressedEmail):
        await render(w["db"], job, w["settings"])


async def test_notification_send_rolls_back_with_business_transaction(notifications):
    w = notifications
    await NotificationService(w["db"]).send(NotificationSend(**payload(w)))
    await w["db"].rollback()
    assert not await w["db"].scalar(select(NotificationMessage.id))
    assert not await w["db"].scalar(select(NotificationReceipt.id))


async def test_soft_deleted_recipient_suppresses_queued_email(notifications):
    from app.modules.users.models import User, UserStatus

    w = notifications
    await flows.call(
        w, "POST", "/admin/notifications", payload(w, channels=["EMAIL"]), expected=201
    )
    job = await w["db"].scalar(select(EmailJob))
    user = await w["db"].get(User, w["users"]["volunteer"])
    user.deleted_at = now()
    user.status = UserStatus.DEACTIVATED
    user.deleted_by_user_id = user.id
    user.deletion_reason = "Synthetic notification validation"
    await w["db"].commit()
    with pytest.raises(SuppressedEmail, match="RECIPIENT_CHANGED"):
        await render(w["db"], job, w["settings"])


async def test_broker_reservation_claim_duplicates_and_recovery(notifications):
    w = notifications
    await flows.call(
        w, "POST", "/admin/notifications", payload(w, channels=["EMAIL"]), expected=201
    )

    class Broker:
        def __init__(self):
            self.calls = []

        def send_task(self, *args, **kwargs):
            self.calls.append((args, kwargs))

    broker = Broker()
    assert await publish_email_jobs(w["sessions"], w["settings"], broker) == 1
    assert await publish_email_jobs(w["sessions"], w["settings"], broker) == 0
    identifier, token = map(uuid.UUID, broker.calls[0][1]["args"])
    owner = uuid.uuid4()
    assert await claim_one(
        w["db"], identifier, token, owner=owner, lease_seconds=120, max_attempts=5
    )
    assert not await claim_one(
        w["db"],
        identifier,
        token,
        owner=uuid.uuid4(),
        lease_seconds=120,
        max_attempts=5,
    )


async def test_regular_backlog_leaves_publication_capacity_for_verification(
    notifications,
):
    w = notifications
    service = EmailService(w["db"])
    for offset in (0, 500):
        await service.enqueue_many(
            [
                EmailEnqueue(
                    recipient_email=f"bulk-{index}@example.com",
                    template_name="TRANSACTIONAL",
                    context={"subject": "Fixture", "text": "Synthetic backlog"},
                    idempotency_key=f"backlog:{index}",
                )
                for index in range(offset, offset + 500)
            ]
        )
    await w["db"].commit()
    broker = MagicMock()
    assert await publish_email_jobs(w["sessions"], w["settings"], broker) == 28
    assert await publish_email_jobs(w["sessions"], w["settings"], broker) == 0
    urgent = await service.enqueue(
        EmailEnqueue(
            recipient_email="verification@example.com",
            template_name="EMAIL_VERIFICATION",
            context={
                "verification_id": str(uuid.uuid4()),
                "user_id": str(uuid.uuid4()),
            },
            idempotency_key="backlog:urgent",
        )
    )
    await w["db"].commit()
    broker.reset_mock()
    assert await publish_email_jobs(w["sessions"], w["settings"], broker) == 1
    assert broker.send_task.call_args.kwargs["queue"].endswith(".email_critical")
    assert broker.send_task.call_args.kwargs["args"][0] == str(urgent.id)
    first_token = uuid.UUID(broker.send_task.call_args.kwargs["args"][1])
    assert await claim_one(
        w["db"],
        urgent.id,
        first_token,
        owner=uuid.uuid4(),
        lease_seconds=120,
        max_attempts=5,
    )
    urgent.broker_lease_until = urgent.lease_expires_at = now() - timedelta(seconds=1)
    await w["db"].commit()
    assert await publish_email_jobs(w["sessions"], w["settings"], broker) == 1
    next_token = uuid.UUID(broker.send_task.call_args.kwargs["args"][1])
    assert next_token != first_token
    owner = uuid.uuid4()
    assert not await claim_one(
        w["db"], urgent.id, first_token, owner=owner, lease_seconds=120, max_attempts=5
    )
    assert await claim_one(
        w["db"], urgent.id, next_token, owner=owner, lease_seconds=120, max_attempts=5
    )


async def test_workflow_inbox_independent_of_email_enabled_and_paging(notifications):
    w = notifications
    w["db"].add(
        WorkflowEvent(
            topic="coordinator_application.APPROVED",
            recipient_user_id=w["users"]["volunteer"],
            payload={"entity_id": str(uuid.uuid4())},
        )
    )
    await w["db"].commit()
    await dispatch_batch(
        w["db"], w["settings"].model_copy(update={"email_enabled": False})
    )
    rows = await flows.call(w, "GET", "/me/notifications", as_user="volunteer")
    assert len(rows) == 1 and "approved" in rows[0]["title"]
    for n in range(3):
        await flows.call(
            w,
            "POST",
            "/admin/notifications",
            payload(w, idempotency_key=f"page-{n}"),
            expected=201,
        )
    response = await w["client"].get(
        "/api/v1/me/notifications?limit=2", headers=w["headers"]["volunteer"]
    )
    cursor = response.json()["meta"]["next_cursor"]
    assert cursor
    following = await flows.call(
        w, "GET", "/me/notifications?limit=2&cursor=" + cursor, as_user="volunteer"
    )
    assert len(following) == 2
    await flows.call(
        w, "GET", "/me/notifications?cursor=bad", as_user="volunteer", expected=422
    )


async def test_review_pages_keep_one_message_and_reach_every_reviewer(
    notifications, monkeypatch
):
    from app.modules.notifications.services import dispatch
    from app.modules.users.models import User

    w = notifications
    first = await w["db"].get(User, w["users"]["volunteer"])
    second = await w["db"].get(User, w["users"]["applicant"])
    event = WorkflowEvent(
        topic="coordinator_application.REVIEW_REQUIRED",
        payload={"entity_id": str(uuid.uuid4())},
    )
    w["db"].add(event)
    await w["db"].commit()

    def show(user, name, more):
        async def page(*args, **kwargs):
            return [user], user.id, more

        async def submitter(*args):
            return name, None

        monkeypatch.setattr(dispatch, "reviewer_page", page)
        monkeypatch.setattr(dispatch, "submission_details", submitter)

    show(first, "Tashi", True)
    await dispatch_batch(w["db"], w["settings"])
    await w["db"].refresh(event)
    assert event.processed_at is None

    # A name changed between pages must not conflict with the stored message.
    show(second, "Renamed", False)
    await dispatch_batch(w["db"], w["settings"])
    await w["db"].refresh(event)
    assert event.processed_at is not None and event.dispatch_status == "QUEUED"
    message = await w["db"].scalar(
        select(NotificationMessage).where(
            NotificationMessage.workflow_event_id == event.id
        )
    )
    assert message.title == "Coordinator application awaiting your review"
    assert message.body.startswith("Tashi submitted a coordinator application.")
    jobs = list(
        await w["db"].scalars(
            select(EmailJob).where(EmailJob.template_name == "REVIEW_DIGEST")
        )
    )
    assert {
        job.recipient_user_id
        for job in jobs
        if str(event.id) in job.context["event_ids"]
    } == {first.id, second.id}


async def test_retention_preserves_pending_email_and_recent_receipts(notifications):
    w = notifications
    await flows.call(w, "POST", "/admin/notifications", payload(w), expected=201)
    message = await w["db"].scalar(select(NotificationMessage))
    job = await w["db"].scalar(select(EmailJob))
    message.created_at = job.created_at = now() - timedelta(days=200)
    await w["db"].commit()
    await cleanup(w["sessions"], w["settings"])
    assert await w["db"].get(NotificationMessage, message.id)
    assert await w["db"].get(EmailJob, job.id)
    receipt = await w["db"].scalar(select(NotificationReceipt))
    receipt.created_at = now() - timedelta(days=200)
    await w["db"].commit()
    await cleanup(w["sessions"], w["settings"])
    assert await w["db"].scalar(select(NotificationReceipt.id))
    assert await w["db"].scalar(select(NotificationMessage.id))
    job.status = "CANCELLED"
    await w["db"].commit()
    await cleanup(w["sessions"], w["settings"])
    assert not await w["db"].scalar(select(NotificationReceipt.id))
    assert not await w["db"].scalar(select(NotificationMessage.id))
    assert not await w["db"].scalar(select(EmailJob.id))


@pytest.mark.asyncio
async def test_a_failing_event_waits_without_holding_up_the_others(
    notifications, monkeypatch, caplog
):
    from app.modules.emails.services.monitoring import delivery_issues
    from app.modules.notifications.services import dispatch

    w, db = notifications, notifications["db"]
    current = datetime.now(UTC)
    broken, healthy = (
        WorkflowEvent(topic=f"test.{name}", payload={}, created_at=current - age)
        for name, age in (
            ("broken", timedelta(minutes=11)),
            ("healthy", timedelta(minutes=5)),
        )
    )
    db.add_all([broken, healthy])
    await db.commit()

    async def deliver(db, event, settings):
        if event is broken:
            event.notification_cursor = uuid.uuid4()
            await db.execute(text("SELECT private_value FROM missing_table"))
        return 1, True

    monkeypatch.setattr(dispatch, "dispatch_event", deliver)
    await dispatch_batch(db, w["settings"])
    assert healthy.processed_at is not None
    assert broken.processed_at is None and broken.notification_cursor is None
    assert broken.dispatch_attempts == 1
    assert broken.dispatch_retry_at > datetime.now(UTC)
    assert "private_value" not in caplog.text
    assert "events_delayed" in await delivery_issues(db, w["settings"], current)

    # Nothing is tried again before its time.
    assert await dispatch_batch(db, w["settings"]) == 0
    for _ in range(dispatch.MAX_DISPATCH_ATTEMPTS - 1):
        assert broken.processed_at is None
        broken.dispatch_retry_at = datetime.now(UTC) - timedelta(seconds=1)
        await db.commit()
        await dispatch_batch(db, w["settings"])
    assert broken.dispatch_status == "FAILED" and broken.processed_at is not None
    issues = await delivery_issues(db, w["settings"], datetime.now(UTC))
    assert "events_failed" in issues and "events_delayed" not in issues


@pytest.mark.asyncio
async def test_an_event_recovers_after_a_temporary_failure(notifications, monkeypatch):
    from app.modules.notifications.services import dispatch

    w, db = notifications, notifications["db"]
    event = WorkflowEvent(
        topic="test.temporary", payload={}, dispatch_attempts=3, dispatch_retry_at=None
    )
    db.add(event)
    await db.commit()

    async def deliver(*args):
        return 1, True

    monkeypatch.setattr(dispatch, "dispatch_event", deliver)
    await dispatch_batch(db, w["settings"])
    assert event.dispatch_status == "QUEUED" and event.processed_at is not None
    assert event.dispatch_attempts == 0 and event.dispatch_error_code is None


@pytest.mark.asyncio
async def test_urgent_news_overtakes_a_queue_of_routine_email(notifications):
    w, db = notifications, notifications["db"]
    await EmailService(db).enqueue_many(
        [
            EmailEnqueue(
                recipient_email=f"routine-{n}@example.com",
                template_name="TRANSACTIONAL",
                context={"subject": "Routine", "text": "Synthetic backlog"},
                idempotency_key=f"routine:{n}",
            )
            for n in range(300)
        ]
    )
    notice = NotificationSend.model_validate(payload(w))
    await NotificationService(db).send(notice, urgent=True)
    await db.commit()
    urgent = await db.scalar(select(EmailJob).where(EmailJob.priority == 1))
    assert urgent.template_name == "NOTIFICATION"
    celery = MagicMock()
    assert await publish_email_jobs(w["sessions"], w["settings"], celery) < 300
    first = celery.send_task.call_args_list[0].kwargs
    assert first["args"][0] == str(urgent.id)
    # Account email keeps its own queue.
    assert first["queue"].endswith(".email")


@pytest.mark.asyncio
async def test_a_decision_leaves_the_request_for_a_resubmission_unread(notifications):
    from app.modules.notifications.services.reviews import mark_review_handled

    w, db = notifications, notifications["db"]
    decided, entity = now(), uuid.uuid4()
    for name, created in (("before", -1), ("after", 1)):
        event = WorkflowEvent(
            topic="volunteer_application.REVIEW_REQUIRED",
            payload={"entity_id": str(entity)},
            created_at=decided + timedelta(minutes=created),
            processed_at=decided,
        )
        db.add(event)
        await db.flush()
        await NotificationService(db).send(
            NotificationSend.model_validate(
                payload(
                    w,
                    title=name,
                    channels=["IN_APP"],
                    idempotency_key=f"workflow-inbox:{event.id}",
                )
            )
        )
    await db.execute(update(NotificationReceipt).values(signaled_at=decided))
    await mark_review_handled(db, "volunteer_application", entity, before=decided)
    rows = await db.execute(
        select(
            NotificationMessage.title,
            NotificationReceipt.read_at,
            NotificationReceipt.signaled_at,
        ).join(NotificationReceipt)
    )
    state = {title: (read, signaled) for title, read, signaled in rows}
    assert state["before"][0] is not None and state["before"][1] is None
    assert state["after"] == (None, decided)
