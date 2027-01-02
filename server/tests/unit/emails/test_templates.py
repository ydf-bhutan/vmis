import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.modules.auth.models import AccountActionToken
from app.modules.auth.services.account_link_tokens import token_for as account_token_for
from app.modules.emails.services.template_accounts import SuppressedEmail
from app.modules.emails.services.templates import render
from app.modules.emails.templates import (
    account_action_email,
    account_notice_email,
    event_facts,
    notification_email,
    render_html,
    render_text,
    review_digest_email,
    verification_email,
    with_notification_copy,
    workflow_email,
)
from app.modules.emails.templates.account import ACCOUNT_NOTICES
from app.modules.emails.templates.formatting import readable_expiry
from app.modules.emails.templates.layout import safe_action_url
from app.modules.emails.templates.workflow import WORKFLOW_LABELS
from app.modules.notifications.models import NotificationMessage
from app.modules.onboarding.models import EmailVerification, WorkflowEvent
from app.modules.onboarding.services.email_verification import hash_code, token_for
from app.modules.users.models import UserStatus
from tests.support.email import config
from tests.support.factories import make_user

EXPIRY = datetime(2026, 10, 30, 11, 51, 40, 200520, tzinfo=UTC)
FRONTEND = "https://vmis.test"


@pytest.mark.parametrize(
    "domain,path",
    [
        (
            "organization_request",
            "/dashboard/my-organizations/requests/10000000-0000-4000-8000-000000000001",
        ),
        ("organization_membership", "/dashboard/my-organizations"),
        ("volunteer_consent", "/dashboard/profile/participation"),
    ],
)
def test_owner_review_updates_link_to_the_owner_workspace(domain, path):
    template = workflow_email(
        domain, "REJECTED", "10000000-0000-4000-8000-000000000001", FRONTEND
    )
    assert template.action_url == FRONTEND + path
    reviewer = workflow_email(
        domain, "REVIEW_REQUIRED", "10000000-0000-4000-8000-000000000001", FRONTEND
    )
    assert reviewer.action_url != template.action_url


def test_review_digest_links_single_items_and_groups_repeats():
    template = review_digest_email(
        [
            ("volunteer_application", "app-1", False),
            ("volunteer_consent", "consent-1", False),
            ("volunteer_consent", "consent-2", False),
            ("coordinator_application", "coord-1", True),
        ],
        FRONTEND,
    )
    assert template.subject == "You have 4 items to review"
    assert template.items == (
        ("Volunteer application", FRONTEND + "/dashboard/volunteer-applications/app-1"),
        ("2 consent submissions", FRONTEND + "/dashboard/volunteer-consents"),
        ("PSEA certificate", FRONTEND + "/dashboard/coordinator-applications/coord-1"),
    )
    text, html = render_text(template), render_html(template)
    for label, url in template.items:
        assert f"{label}:\n{url}" in text
        assert f'href="{url}"' in html


class EmailMarkup(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.text = ""
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.text += data


FOOTER_LINKS = (
    "https://www.facebook.com/BHUTAN.YDF/",
    "https://www.instagram.com/ydfse_bhutan/",
    "https://www.youtube.com/channel/",
    "https://www.bhutanyouth.org/",
    "mailto:info@bhutanyouth.org",
    "tel:+9752327483",
)


def assert_only_footer_links_and_inline_images(markup):
    assert all(
        attrs["href"].startswith(FOOTER_LINKS)
        for tag, attrs in markup.tags
        if tag == "a"
    )
    images = [attrs for tag, attrs in markup.tags if tag == "img"]
    assert [image["src"] for image in images] == [
        "cid:logo@vmis",
        "cid:facebook@vmis",
        "cid:instagram@vmis",
        "cid:youtube@vmis",
    ]
    assert all(image["alt"] for image in images)


def database(get, *, scalars=None, rows=()):
    """Session double: `rows` are the first-name row, or event details then name."""
    db = AsyncMock()
    db.get.side_effect = get
    db.scalar.side_effect = scalars
    results = iter(rows)
    db.execute.side_effect = lambda *_: SimpleNamespace(
        one_or_none=lambda: next(results, None)
    )
    return db


@pytest.mark.parametrize("notice", ACCOUNT_NOTICES)
def test_account_notices_never_offer_a_way_to_sign_in(notice):
    template = account_notice_email(notice, EXPIRY)
    assert template.action_url is None and template.code is None
    assert not template.items
    assert readable_expiry(EXPIRY) in render_text(template, FRONTEND)
    for content in (render_html(template, FRONTEND), render_text(template, FRONTEND)):
        for path in ("token", "/login", "/set-password", "/forgot-password"):
            assert path not in content


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "notice,status,replaced,sent",
    [
        ("PASSWORD_CHANGED", UserStatus.ACTIVE, False, True),
        ("PASSWORD_CHANGED", UserStatus.ACTIVE, True, False),
        ("PASSWORD_CHANGED", UserStatus.DEACTIVATED, False, False),
        ("EMAIL_REPLACED", UserStatus.ACTIVE, True, True),
        ("EMAIL_REPLACED", UserStatus.DEACTIVATED, True, True),
        ("EMAIL_REPLACED", UserStatus.ACTIVE, False, False),
        ("DEACTIVATED", UserStatus.DEACTIVATED, False, True),
        ("DEACTIVATED", UserStatus.DEACTIVATED, True, False),
        ("DEACTIVATED", UserStatus.ACTIVE, False, False),
        ("REACTIVATED", UserStatus.ACTIVE, False, True),
        ("REACTIVATED", UserStatus.DEACTIVATED, False, False),
        ("DELETED_BY_ADMIN", UserStatus.DEACTIVATED, False, True),
        ("DELETED_BY_ADMIN", UserStatus.DEACTIVATED, True, False),
        ("DELETED_BY_OWNER", UserStatus.DEACTIVATED, False, True),
        ("USERNAME_CHANGED", UserStatus.ACTIVE, False, True),
        ("USERNAME_CHANGED", UserStatus.ACTIVE, True, False),
        ("RECOVERY_CODE_USED", UserStatus.DEACTIVATED, False, False),
    ],
)
@pytest.mark.parametrize("deleted", [False, True])
async def test_account_notices_reach_only_the_intended_mailbox(
    notice, status, replaced, sent, deleted
):
    settings = config(email_from_address="sender@example.com", frontend_url=FRONTEND)
    user = make_user(status=status, deleted_at=EXPIRY if deleted else None)
    job = SimpleNamespace(
        id=uuid.uuid4(),
        recipient_user_id=user.id,
        recipient_email="previous@example.com" if replaced else user.email,
        template_name="ACCOUNT_NOTICE",
        context={"notice": notice, "occurred_at": EXPIRY.isoformat()},
    )
    db = database(lambda model, key: user)
    if sent and deleted == notice.startswith("DELETED_"):
        message = await render(db, job, settings)
        assert message["To"] == job.recipient_email
        if replaced:
            assert user.email not in message.as_string()
    else:
        with pytest.raises(SuppressedEmail, match="RECIPIENT_CHANGED"):
            await render(db, job, settings)


def test_otp_is_one_selectable_code_and_readable_expiry_without_false_copy_button():
    template = verification_email("001234", EXPIRY)
    html, plain = render_html(template), render_text(template)
    markup = EmailMarkup(html)
    assert html.count("001234") == plain.count("001234") == 1
    assert ">001234</span>" in html
    assert "001234" not in template.subject + template.preheader
    assert "5:51 PM on 30 October 2026 (Bhutan time)" in html and "5:51 PM" in plain
    assert ".200520" not in html and "T17:" not in html
    assert "Do not share this code" in plain
    assert not any(
        tag in {"button", "form", "script", "input"} for tag, _ in markup.tags
    )
    assert_only_footer_links_and_inline_images(markup)
    assert "Copy code" not in html


@pytest.mark.parametrize(
    "value", ["12345", "1234567", "12 345", "abcdef", "１２３４５６"]
)
def test_verification_template_rejects_non_six_digit_codes(value):
    with pytest.raises(ValueError):
        verification_email(value, EXPIRY)


def test_expiry_requires_timezone_and_handles_bhutan_date_rollover():
    assert (
        readable_expiry(datetime(2026, 12, 31, 20, 10, tzinfo=UTC))
        == "2:10 AM on 1 January 2027 (Bhutan time)"
    )
    with pytest.raises(ValueError):
        readable_expiry(EXPIRY.replace(tzinfo=None))


@pytest.mark.parametrize(
    "purpose,label,title",
    [
        ("INVITATION", "Set up my account", "Welcome to VMIS"),
        ("RECOVERY", "Reset my password", "Reset your password"),
    ],
)
def test_account_links_have_distinct_instructions_expiry_and_text_fallback(
    purpose, label, title
):
    url = FRONTEND + "/set-password?token=synthetic&source=email"
    template = account_action_email(purpose, url, EXPIRY)
    html, plain = render_html(template), render_text(template)
    assert template.title == title
    assert label in html and label in plain
    assert "token=synthetic&amp;source=email" in html
    assert url in plain
    assert "If the button does not work" in html
    assert "works once" in html
    assert "expires at 5:51 PM" in html
    assert "ignore this email" in plain


@pytest.mark.parametrize("domain", list(WORKFLOW_LABELS))
@pytest.mark.parametrize(
    "action",
    [
        "SUBMITTED",
        "RESUBMITTED",
        "APPROVED",
        "VERIFIED",
        "REVISION_REQUESTED",
        "REJECTED",
        "CANCELLED",
        "REVIEW_REQUIRED",
    ],
)
def test_every_workflow_has_matching_html_and_plain_copy_and_appropriate_destination(
    domain, action
):
    template = workflow_email(domain, action, "synthetic-reference", FRONTEND)
    html, plain = render_html(template), render_text(template)
    assert template.title in html and template.title in plain
    assert "Reference" not in html + plain
    assert "synthetic-reference" not in EmailMarkup(html).text
    assert template.action_url in plain
    assert template.action_label in html
    assert "VMIS" in html and "Bhutan Youth Development Fund" in html
    if action == "REVIEW_REQUIRED":
        assert "assigned scope" in plain
        assert template.action_label == "Review submission"
        if domain == "organization_membership":
            assert template.action_url == (
                FRONTEND + "/dashboard/organization-memberships/synthetic-reference"
            )
    elif domain == "coordinator_application":
        assert (
            template.action_url == FRONTEND + "/dashboard/my-coordinator-applications"
        )
    if action == "REVISION_REQUESTED":
        assert "reviewer feedback" in plain and "resubmit" in plain


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "data:text/html,x",
        "//evil.test",
        "https://user:password@evil.test",
        "https://vmis.test/\nattack",
        "https://vmis.test\\@evil.test",
        "https://[",
        "https://vmis.test:bad/",
    ],
)
def test_unsafe_action_urls_are_never_rendered_as_links(url):
    template = notification_email("Update", "Plain text", url)
    assert safe_action_url(url) is None
    assert_only_footer_links_and_inline_images(EmailMarkup(render_html(template)))
    assert url not in render_text(template)


def test_dynamic_html_is_escaped_and_line_breaks_preserved_without_active_content():
    html = render_html(
        notification_email(
            '<script>alert("title")</script>',
            'First <img src=x onerror="attack()">\nSecond & safe\n\nAnother paragraph',
            FRONTEND + '/dashboard?q="quoted"',
        )
    )
    markup = EmailMarkup(html)
    assert (
        "&lt;script&gt;" in html and "&lt;img" in html and "Second &amp; safe" in html
    )
    assert "<br>Second" in html
    assert not any(
        tag in {"script", "iframe", "form", "button"} for tag, _ in markup.tags
    )
    assert sum(tag == "img" for tag, _ in markup.tags) == 4
    assert all(
        not any(name.startswith("on") for name in attrs) for _, attrs in markup.tags
    )


@pytest.mark.asyncio
async def test_transactional_legacy_html_cannot_bypass_the_shared_layout():
    job = SimpleNamespace(
        id=uuid.uuid4(),
        recipient_user_id=None,
        recipient_email="recipient@example.com",
        template_name="TRANSACTIONAL",
        context={
            "subject": "A system update",
            "text": "Authoritative text <safe>",
            "html": "<script>bad()</script><p>Unbranded custom body</p>",
        },
    )
    message = await render(
        AsyncMock(),
        job,
        config(email_from_address="sender@example.com", frontend_url=FRONTEND),
    )
    assert message.get_content_type() == "multipart/alternative"
    html = message.get_body(preferencelist=("html",)).get_content()
    plain = message.get_body(preferencelist=("plain",)).get_content()
    assert "Authoritative text &lt;safe&gt;" in html
    assert "Authoritative text <safe>" in plain
    assert "Unbranded custom body" not in html and "<script>" not in html
    assert "Bhutan Youth Development Fund" in html
    assert message["Message-ID"] == f"<{job.id}@example.com>"
    assert message["Reply-To"] == "info@bhutanyouth.org"
    assert message["Auto-Submitted"] == "auto-generated"
    assert message["X-Auto-Response-Suppress"] == "OOF, AutoReply"
    without_reply = config(
        email_from_address="sender@example.com",
        email_reply_to_address=None,
        frontend_url=FRONTEND,
    )
    assert (await render(AsyncMock(), job, without_reply))["Reply-To"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize("purpose", ["INVITATION", "RECOVERY"])
async def test_account_jobs_use_shared_templates_and_suppress_used_links(purpose):
    settings = config(email_from_address="sender@example.com", frontend_url=FRONTEND)
    user = make_user(
        status=UserStatus.PENDING if purpose == "INVITATION" else UserStatus.ACTIVE
    )
    identifier = uuid.uuid4()
    action = SimpleNamespace(
        id=identifier,
        user_id=user.id,
        purpose=purpose,
        used_at=None,
        expires_at=datetime.now(UTC) + timedelta(hours=1),
        token_hash=hashlib.sha256(
            account_token_for(identifier, settings).encode()
        ).hexdigest(),
    )
    db = database(
        lambda model, key: action if model is AccountActionToken else user,
        rows=[SimpleNamespace(first_name="Tashi", full_name="Tashi Dorji")],
    )
    job = SimpleNamespace(
        id=uuid.uuid4(),
        recipient_user_id=user.id,
        recipient_email=user.email,
        template_name="ACCOUNT_ACTION",
        context={"token_id": str(identifier)},
    )
    message = await render(db, job, settings)
    assert (
        "Bhutan Youth Development Fund"
        in message.get_body(preferencelist=("html",)).get_content()
    )
    assert "Hello Tashi,\n" in message.get_body(preferencelist=("plain",)).get_content()
    assert (
        "set-password?token="
        in message.get_body(preferencelist=("plain",)).get_content()
    )
    action.used_at = datetime.now(UTC)
    with pytest.raises(SuppressedEmail, match="ACCOUNT_LINK_NOT_CURRENT"):
        await render(db, job, settings)


@pytest.mark.asyncio
async def test_otp_render_uses_current_challenge_and_keeps_plain_code_out_of_job_context():
    settings = config(email_from_address="sender@example.com", frontend_url=FRONTEND)
    user = make_user(email_verified_at=None)
    identifier = uuid.uuid4()
    code = token_for(identifier, settings)
    challenge = SimpleNamespace(
        id=identifier,
        user_id=user.id,
        email=user.email,
        consumed_at=None,
        expires_at=datetime.now(UTC) + timedelta(minutes=10),
        token_hash=hash_code(identifier, code, settings),
    )
    db = database(lambda model, key: challenge if model is EmailVerification else user)
    job = SimpleNamespace(
        id=uuid.uuid4(),
        recipient_user_id=user.id,
        recipient_email=user.email,
        template_name="EMAIL_VERIFICATION",
        context={"verification_id": str(identifier), "user_id": str(user.id)},
    )
    message = await render(db, job, settings)
    assert code not in str(job.context)
    assert code not in message["Subject"]
    for subtype in ("plain", "html"):
        content = message.get_body(preferencelist=(subtype,)).get_content()
        assert content.count(code) == 1
        assert "Hello," in content
    challenge.consumed_at = datetime.now(UTC)
    with pytest.raises(SuppressedEmail, match="CHALLENGE_NOT_CURRENT"):
        await render(db, job, settings)


@pytest.mark.asyncio
async def test_workflow_owner_link_stays_out_of_management_and_rechecks_preferences():
    settings = config(email_from_address="sender@example.com", frontend_url=FRONTEND)
    user = make_user()
    event = SimpleNamespace(
        topic="coordinator_application.REVISION_REQUESTED",
        recipient_user_id=user.id,
        payload={"entity_id": str(uuid.uuid4())},
    )
    db = database(lambda model, key: event if model is WorkflowEvent else user)
    db.scalar.return_value = None
    job = SimpleNamespace(
        id=uuid.uuid4(),
        recipient_user_id=user.id,
        recipient_email=user.email,
        template_name="WORKFLOW_NOTIFICATION",
        context={"event_id": str(uuid.uuid4())},
    )
    message = await render(db, job, settings)
    assert (
        "/dashboard/my-coordinator-applications"
        in message.get_body(preferencelist=("plain",)).get_content()
    )
    db.scalar.return_value = SimpleNamespace(email=False)
    with pytest.raises(SuppressedEmail, match="PREFERENCE_DISABLED"):
        await render(db, job, settings)


@pytest.mark.asyncio
async def test_reviewer_template_is_suppressed_when_scope_is_lost(monkeypatch):
    settings = config(email_from_address="sender@example.com", frontend_url=FRONTEND)
    user = make_user()
    event = SimpleNamespace(
        topic="coordinator_application.REVIEW_REQUIRED",
        recipient_user_id=None,
        payload={"entity_id": str(uuid.uuid4())},
    )
    db = database(lambda model, key: event if model is WorkflowEvent else user)
    db.scalar.return_value = None
    job = SimpleNamespace(
        id=uuid.uuid4(),
        recipient_user_id=user.id,
        recipient_email=user.email,
        template_name="WORKFLOW_NOTIFICATION",
        context={"event_id": str(uuid.uuid4())},
    )
    reviewers = AsyncMock(return_value=[user])
    for module in (
        "app.modules.emails.services.template_digests",
        "app.modules.emails.services.templates",
    ):
        monkeypatch.setattr(f"{module}.reviewers", reviewers)
    message = await render(db, job, settings)
    assert (
        "Review submission" in message.get_body(preferencelist=("html",)).get_content()
    )
    assert (
        "/dashboard/coordinator-applications"
        in message.get_body(preferencelist=("plain",)).get_content()
    )
    reviewers.return_value = []
    with pytest.raises(SuppressedEmail, match="REVIEW_NO_LONGER_AUTHORIZED"):
        await render(db, job, settings)


@pytest.mark.asyncio
async def test_notification_jobs_keep_custom_copy_escaped_in_shared_shell():
    settings = config(email_from_address="sender@example.com", frontend_url=FRONTEND)
    user = make_user()
    notification = SimpleNamespace(
        type="CUSTOM_UPDATE",
        idempotency_key="custom",
        expires_at=None,
        category="EVENT",
        email_subject="An event update",
        title="Fallback title",
        email_body="New date <script>unsafe</script>\n\nCheck your event details.",
        body="Fallback body",
        action_path="/dashboard/my-participation",
    )
    db = database(
        lambda model, key: notification if model is NotificationMessage else user,
        scalars=[SimpleNamespace(), None],
    )
    job = SimpleNamespace(
        id=uuid.uuid4(),
        recipient_user_id=user.id,
        recipient_email=user.email,
        template_name="NOTIFICATION",
        context={"message_id": str(uuid.uuid4())},
    )
    message = await render(db, job, settings)
    html = message.get_body(preferencelist=("html",)).get_content()
    plain = message.get_body(preferencelist=("plain",)).get_content()
    assert message["Subject"] == "An event update"
    assert "Bhutan Youth Development Fund" in html
    assert "&lt;script&gt;unsafe&lt;/script&gt;" in html and "<script>" not in html
    assert "<script>unsafe</script>" in plain
    assert FRONTEND + "/dashboard/my-participation" in plain


@pytest.mark.asyncio
async def test_logo_and_icons_travel_inside_the_message():
    job = SimpleNamespace(
        id=uuid.uuid4(),
        recipient_user_id=None,
        recipient_email="recipient@example.com",
        template_name="TRANSACTIONAL",
        context={"subject": "Update", "text": "Hello"},
    )
    message = await render(
        database(None),
        job,
        config(email_from_address="sender@example.com", frontend_url=FRONTEND),
    )
    plain, related = message.get_payload()
    assert plain.get_content_type() == "text/plain"
    assert related.get_content_type() == "multipart/related"
    html, *images = related.get_payload()
    sources = {
        attrs["src"]
        for tag, attrs in EmailMarkup(html.get_content()).tags
        if tag == "img"
    }
    assert sources == {"cid:" + image["Content-ID"].strip("<>") for image in images}
    assert all(image.get_content_disposition() == "inline" for image in images)
    assert all(image.get_content().startswith(b"\x89PNG") for image in images)
    assert len(message.as_bytes()) < 60_000
    assert f'href="{FRONTEND}/privacy"' in html.get_content()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "kind,path,key",
    [
        ("EVENT_WAITLIST_PROMOTED", "/dashboard/volunteer-events/{}", "key"),
        ("EVENT_APPROVED", "/dashboard/events/{}", "key"),
        ("EVENT_CANCELLED", "/dashboard/volunteer-events", "event-cancelled:{}"),
    ],
)
async def test_event_notices_add_current_details_and_keep_the_saved_message(
    kind, path, key
):
    event_id, user = uuid.uuid4(), make_user()
    notification = SimpleNamespace(
        type=kind,
        idempotency_key=key.format(event_id),
        expires_at=None,
        category="EVENT",
        email_subject="Clean-up day",
        title="Title",
        email_body="Saved message with a reason.",
        body="Body",
        action_path=path.format(event_id),
    )
    event = (
        "Clean-up day",
        datetime(2026, 10, 31, 3, tzinfo=UTC),
        datetime(2026, 10, 31, 7, tzinfo=UTC),
        "Asia/Thimphu",
        "IN_PERSON",
        "<p>Clock Tower <strong>&lt;Square&gt;</strong></p>",
        None,
    )
    db = database(
        lambda model, key: notification if model is NotificationMessage else user,
        scalars=[
            SimpleNamespace(),
            None,
            # The volunteer still has a place, and the cancelled event is not over.
            uuid.uuid4() if kind == "EVENT_WAITLIST_PROMOTED" else None,
        ],
        rows=[event, SimpleNamespace(first_name=None, full_name="Pema Lhamo")],
    )
    job = SimpleNamespace(
        id=uuid.uuid4(),
        recipient_user_id=user.id,
        recipient_email=user.email,
        template_name="NOTIFICATION",
        context={"message_id": str(uuid.uuid4())},
    )
    message = await render(db, job, config(email_from_address="sender@example.com"))
    plain = message.get_body(preferencelist=("plain",)).get_content()
    html = message.get_body(preferencelist=("html",)).get_content()
    assert "Hello Pema," in plain and "Saved message with a reason." in plain
    assert "Date: Saturday, 31 October 2026" in plain
    assert "Time: 9:00 AM to 1:00 PM (Bhutan time)" in plain
    assert "Place: Clock Tower <Square>" in plain
    assert "Clock Tower &lt;Square&gt;" in html
    assert str(event_id) not in EmailMarkup(html).text


def test_event_details_cover_online_multi_day_and_missing_values():
    start = datetime(2026, 10, 31, 3, tzinfo=UTC)
    online = dict(
        event_facts(
            "Talk",
            start,
            start + timedelta(days=1),
            "Asia/Thimphu",
            "VIRTUAL",
            "",
            None,
        )
    )
    assert online["Starts"] == "Saturday, 31 October 2026, 9:00 AM (Bhutan time)"
    assert online["Ends"] == "Sunday, 1 November 2026, 9:00 AM (Bhutan time)"
    assert online["Place"] == "Online"
    assert event_facts("Talk", None, None, "Asia/Thimphu", "IN_PERSON", None, None) == (
        ("Event", "Talk"),
    )


def test_custom_notifications_keep_exactly_their_own_wording():
    template = notification_email("Custom title", "Custom text")
    assert with_notification_copy(template, "ANNOUNCEMENT") is template
