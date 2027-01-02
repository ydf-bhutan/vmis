"""Schema 2 signing, legacy verification, CID keys and the public view."""

import json
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pydantic import SecretStr

from app.modules.events.models import (
    EventCertificate,
    EventCertificateTemplateVersion,
)
from app.modules.events.services import (
    certificate_issuance as certificate_issuance_service,
)
from app.modules.events.services import (
    certificate_signatures as certificate_signatures_service,
)
from app.modules.events.services import certificate_signing as signing
from app.modules.events.services import (
    certificate_verification as certificate_verification_service,
)


@pytest.fixture
def settings(monkeypatch):
    key = Ed25519PrivateKey.generate()
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    value = SimpleNamespace(
        certificate_signing_private_key_pem=SecretStr(pem),
        certificate_signing_private_key_passphrase=None,
        certificate_signing_trusted_public_keys_pem=[],
        certificate_cid_hash_key=None,
        jwt_secret_key="jwt-secret-for-tests",
        frontend_url="https://vmis.example.org/",
    )
    monkeypatch.setattr(signing, "get_settings", lambda: value)
    monkeypatch.setattr(certificate_signatures_service, "get_settings", lambda: value)
    return value


def _template(**changes) -> EventCertificateTemplateVersion:
    values = {
        "id": uuid.uuid4(),
        "version": 3,
        "schema_version": 2,
        "kind": "EVENT",
        "design": "MODERN",
        "template_name": "Event participation",
        "certificate_title": "Certificate of Volunteer Service",
        "participation_text": "for volunteering in",
        "signature_blocks": [
            {
                "name": "Karma Wangchuk",
                "title": "Executive Director",
                "file_id": "00000000-0000-4000-8000-000000000001",
                "sha256": "a" * 64,
            },
            {"name": "  ", "title": "Ignored blank signatory"},
        ],
        "show_event_date": True,
        "show_event_type": False,
        "show_hours": True,
    }
    values.update(changes)
    return EventCertificateTemplateVersion(**values)


def _volunteer(cid: str | None = "12345678901"):
    profile = SimpleNamespace(
        full_name="Tashi Dema", first_name=None, last_name=None, cid=cid
    )
    return SimpleNamespace(id=uuid.uuid4(), email="tashi@example.org", profile=profile)


def _event():
    return SimpleNamespace(
        id=uuid.uuid4(),
        title="Clean Thimphu River Drive",
        event_type=SimpleNamespace(name="Community service"),
        start_at=datetime(2026, 3, 12, 3, tzinfo=UTC),
        end_at=datetime(2026, 3, 14, 9, tzinfo=UTC),
        timezone_name="Asia/Thimphu",
    )


async def _signed(settings, **changes) -> EventCertificate:
    db = AsyncMock()
    db.scalar.return_value = None  # the generated code is unused
    event = _event()
    return await certificate_issuance_service.sign_certificate(
        db,
        _template(**changes),
        _volunteer(),
        Decimal("12.5"),
        event=event,
        registration_id=uuid.uuid4(),
        approved_by_user_id=uuid.uuid4(),
    )


@pytest.mark.asyncio
async def test_schema_two_snapshot_holds_facts_only_and_verifies(settings):
    row = await _signed(settings)
    snapshot = row.snapshot
    raw = json.dumps(snapshot)
    assert snapshot["schema_version"] == 2
    assert snapshot["certificate_code"] == row.certificate_code
    assert row.certificate_code.startswith("YVIA-")
    assert snapshot["recipient_name"] == "Tashi Dema"
    assert snapshot["title"] == "Certificate of Volunteer Service"
    assert snapshot["design"] == "MODERN"
    assert snapshot["details"] == {
        "event_date": True,
        "hours": True,
        "event_type": False,
    }
    assert [item["name"] for item in snapshot["signatories"]] == ["Karma Wangchuk"]
    assert snapshot["asset_digests"]["signature:00000000-0000-4000-8000-000000000001"]
    assert {"logo:ydf", "logo:yvia"} <= set(snapshot["asset_digests"])
    # No images, documents, markup or the volunteer's CID in the signed facts.
    assert "base64" not in raw and "<" not in raw and "12345678901" not in raw
    assert row.pdf_status == "PENDING" and row.cid_hash_key_id == "jwt"
    assert certificate_signatures_service.signature_is_valid(row)


@pytest.mark.asyncio
async def test_tampering_or_an_untrusted_key_invalidates_the_signature(settings):
    row = await _signed(settings)
    row.snapshot = {**row.snapshot, "recipient_name": "Someone Else"}
    assert not certificate_signatures_service.signature_is_valid(row)
    row = await _signed(settings)
    settings.certificate_signing_private_key_pem = None
    assert not certificate_signatures_service.signature_is_valid(row)


@pytest.mark.asyncio
async def test_signing_refuses_a_template_of_the_other_type(settings):
    with pytest.raises(Exception, match="does not match"):
        await _signed(settings, kind="BADGE")


@pytest.mark.asyncio
async def test_legacy_snapshots_still_verify_and_show_the_readable_code(settings):
    certificate_id = uuid.uuid4()
    snapshot = {
        "certificate_number": f"VOL-{certificate_id}",
        "volunteer_name": "Pema Choden",
        "volunteer_cid": "123****8901",
        "volunteer_hours": "4.00",
        "event_title": "Tree planting",
        "certificate_title": "Certificate of Participation",
        "event_start_at": "2026-03-12T03:00:00Z",
        "event_end_at": None,
        "timezone_name": "Asia/Thimphu",
        "show_event_date": True,
        "signature_blocks": [
            {"name": "Signer", "title": "Director", "image_data": "x"}
        ],
    }
    cid_hash = "b" * 64
    algorithm, signature, public, key_id = signing.sign_payload(
        signing.canonical_payload(str(certificate_id), snapshot, cid_hash)
    )
    row = EventCertificate(
        id=certificate_id,
        certificate_code="YVIA-2026-ABCD-EFGH",
        event_id=uuid.uuid4(),
        snapshot=snapshot,
        cid_hash=cid_hash,
        cid_hash_key_id="jwt",
        signature=signature,
        signature_algorithm=algorithm,
        public_key_pem=public,
        key_id=key_id,
        status="ISSUED",
        pdf_status="LEGACY",
        issued_at=datetime(2026, 3, 15, tzinfo=UTC),
    )
    db = AsyncMock()
    db.scalar.return_value = row
    view = await certificate_verification_service.public_certificate_verification(
        db, "yvia 2026 abcd efgh"
    )
    assert view["status"] == "VALID" and view["signature_valid"] is True
    assert view["certificate_code"] == "YVIA-2026-ABCD-EFGH"
    assert view["recipient_name"] == "Pema Choden"
    assert view["signatories"] == [{"name": "Signer", "title": "Director"}]
    rendered = json.dumps(view, default=str)
    assert "123****8901" not in rendered and str(certificate_id) not in rendered
    assert "VOL-" not in rendered and "image_data" not in rendered


@pytest.mark.asyncio
async def test_public_view_hides_pending_and_unknown_certificates(settings):
    row = await _signed(settings)
    db = AsyncMock()
    db.scalar.return_value = row
    with pytest.raises(Exception, match="not found"):
        await certificate_verification_service.public_certificate_verification(
            db, row.certificate_code
        )
    db.scalar.return_value = None
    with pytest.raises(Exception, match="not found"):
        await certificate_verification_service.public_certificate_verification(
            db, "YVIA-2026-ZZZZ-ZZZZ"
        )
    with pytest.raises(Exception, match="not found"):
        await certificate_verification_service.public_certificate_verification(
            db, "not a code"
        )


@pytest.mark.asyncio
async def test_revoked_certificates_report_revoked_with_the_date(settings):
    row = await _signed(settings)
    row.pdf_status, row.pdf_sha256 = "READY", "c" * 64
    row.status, row.revoked_at = "REVOKED", datetime(2026, 12, 18, tzinfo=UTC)
    row.revocation_reason = "Issued in error"
    db = AsyncMock()
    db.scalar.return_value = row
    view = await certificate_verification_service.public_certificate_verification(
        db, row.certificate_code
    )
    assert view["status"] == "REVOKED"
    assert view["revoked_at"] == row.revoked_at
    assert "Issued in error" not in json.dumps(view, default=str)


@pytest.mark.asyncio
async def test_cid_key_falls_back_to_the_jwt_secret_and_survives_rotation(settings):
    old = await _signed(settings)
    db = AsyncMock()
    db.get.return_value = old
    assert await certificate_verification_service.verify_certificate_cid(
        db, old.id, "12345678901"
    )
    assert not await certificate_verification_service.verify_certificate_cid(
        db, old.id, "12345678900"
    )
    # Configuring a dedicated key keeps older JWT-keyed hashes matching.
    settings.certificate_cid_hash_key = SecretStr("dedicated-cid-key")
    assert await certificate_verification_service.verify_certificate_cid(
        db, old.id, "12345678901"
    )
    new = await _signed(settings)
    assert new.cid_hash_key_id.startswith("k") and new.cid_hash != old.cid_hash
    db.get.return_value = new
    assert await certificate_verification_service.verify_certificate_cid(
        db, new.id, "12345678901"
    )
    # A hash made with a key that is no longer configured never matches.
    settings.certificate_cid_hash_key = SecretStr("rotated-away")
    assert not await certificate_verification_service.verify_certificate_cid(
        db, new.id, "12345678901"
    )


@pytest.mark.asyncio
async def test_public_picture_is_drawn_only_for_valid_certificates(settings):
    row = await _signed(settings)
    row.pdf_status = "READY"
    db = AsyncMock()
    db.scalar.return_value = row
    html = await certificate_verification_service.public_certificate_preview(
        db, row.certificate_code
    )
    assert "Tashi Dema" in html and row.certificate_code in html
    assert "Karma Wangchuk" in html
    # Two logos and the QR code; signature images stay off the public page.
    assert html.count("data:image/png;base64,") == 3
    assert '<span class="sig-image"></span>' in html

    for change in (
        {"pdf_status": "PENDING"},
        {"status": "REVOKED"},
        {"snapshot": {**row.snapshot, "recipient_name": "Someone Else"}},
        {"snapshot": {"certificate_number": "VOL-1", "volunteer_name": "Pema"}},
    ):
        altered = await _signed(settings)
        altered.pdf_status = "READY"
        for name, value in change.items():
            setattr(altered, name, value)
        db.scalar.return_value = altered
        with pytest.raises(Exception, match="No certificate picture"):
            await certificate_verification_service.public_certificate_preview(
                db, altered.certificate_code
            )
    db.scalar.return_value = None
    with pytest.raises(Exception, match="No certificate picture"):
        await certificate_verification_service.public_certificate_preview(
            db, "YVIA-2026-ZZZZ-ZZZZ"
        )


def test_old_word_certificates_are_drawn_from_their_signed_details():
    from app.modules.events.services.certificate_designs import render_certificate
    from app.modules.events.services.certificate_output import (
        legacy_certificate_facts,
    )

    row = EventCertificate(
        id=uuid.uuid4(),
        certificate_code="YVIA-2026-ABCD-EFGH",
        event_id=uuid.uuid4(),
        snapshot={
            "volunteer_name": "Pema Choden",
            "volunteer_cid": "12345678901",
            "volunteer_hours": "4.00",
            "event_title": "Tree planting",
            "certificate_title": "Certificate of Appreciation",
            "participation_text": "bearing CID No. {{volunteer_cid}} for helping in",
            "event_start_at": "2026-03-12T03:00:00Z",
            "event_end_at": None,
            "timezone_name": "Asia/Thimphu",
            "document_template_format": "DOCX",
            "signature_blocks": [{"name": "Signer ", "title": "Director"}] * 3,
        },
        status="ISSUED",
        pdf_status="LEGACY",
        issued_at=datetime(2026, 3, 15, tzinfo=UTC),
    )
    facts = legacy_certificate_facts(row)
    assert facts.recipient_name == "Pema Choden"
    assert facts.title == "Certificate of Appreciation"
    assert facts.statement == "for helping in"
    assert facts.verified_hours == Decimal("4.00") and len(facts.signatories) == 2
    html = render_certificate(facts, "https://vmis.example.org/verify/x")
    assert "Tree planting" in html and "12345678901" not in html
    assert "{{" not in html
