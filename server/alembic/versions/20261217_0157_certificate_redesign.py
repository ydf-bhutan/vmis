"""Fixed certificate designs, readable codes and stored, fingerprinted PDFs.

Existing template versions become read-only legacy (schema 1). The previously
active template seeds a schema 2 event template (title, statement and
signatory names; signature images must be uploaded again because legacy
images were stored inline). A default badge template is added. Issued
certificates keep their signed snapshots; each receives a readable code and is
marked LEGACY so its PDF is rendered once and stored on first request.
"""

import secrets
import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261217_0157"
down_revision = "20261217_0156"
branch_labels = None
depends_on = None

TEMPLATES = "event_certificate_template_versions"
ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
ISSUER = "Bhutan Youth Development Fund · Young Volunteers In Action"


def _code(year: int, used: set[str]) -> str:
    while True:
        random = "".join(secrets.choice(ALPHABET) for _ in range(8))
        code = f"YVIA-{year:04d}-{random[:4]}-{random[4:]}"
        if code not in used:
            used.add(code)
            return code


def _trim(value: str | None, limit: int, fallback: str) -> str:
    text = " ".join((value or "").split())
    if not text:
        return fallback
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut or text[:limit]


def _signatories(blocks: list | None) -> list[dict[str, str]]:
    result = []
    for block in blocks or []:
        if not isinstance(block, dict):
            continue
        name = _trim(block.get("name"), 80, "")
        if name:
            result.append({"name": name, "title": _trim(block.get("title"), 80, "")})
    return result[:2]


def upgrade() -> None:
    bind = op.get_bind()

    # Templates: schema version, type and fixed design.
    op.add_column(
        TEMPLATES,
        sa.Column("schema_version", sa.Integer(), server_default="1", nullable=False),
    )
    op.add_column(
        TEMPLATES,
        sa.Column("kind", sa.String(10), server_default="EVENT", nullable=False),
    )
    op.add_column(TEMPLATES, sa.Column("design", sa.String(20)))
    op.add_column(
        TEMPLATES,
        sa.Column("show_hours", sa.Boolean(), server_default=sa.true(), nullable=False),
    )
    op.drop_index("uq_event_certificate_template_active", table_name=TEMPLATES)

    templates = sa.table(
        TEMPLATES,
        sa.column("id", sa.Uuid()),
        sa.column("version", sa.Integer()),
        sa.column("template_name", sa.String()),
        sa.column("brand_label", sa.String()),
        sa.column("certificate_title", sa.String()),
        sa.column("intro_text", sa.String()),
        sa.column("participation_text", sa.Text()),
        sa.column("accent_color", sa.String()),
        sa.column("orientation", sa.String()),
        sa.column("text_color", sa.String()),
        sa.column("font_family", sa.String()),
        sa.column("signature_blocks", postgresql.JSONB()),
        sa.column("show_event_type", sa.Boolean()),
        sa.column("show_event_date", sa.Boolean()),
        sa.column("show_certificate_number", sa.Boolean()),
        sa.column("show_hours", sa.Boolean()),
        sa.column("schema_version", sa.Integer()),
        sa.column("kind", sa.String()),
        sa.column("design", sa.String()),
        sa.column("is_active", sa.Boolean()),
        sa.column("created_by_user_id", sa.Uuid()),
    )
    active = (
        bind.execute(
            sa.select(
                templates.c.certificate_title,
                templates.c.participation_text,
                templates.c.signature_blocks,
                templates.c.show_event_type,
                templates.c.show_event_date,
                templates.c.created_by_user_id,
            ).where(templates.c.is_active.is_(True))
        )
        .mappings()
        .first()
    )
    latest = bind.scalar(sa.select(sa.func.max(templates.c.version))) or 0
    bind.execute(sa.update(templates).values(is_active=False))
    signatories = _signatories(active["signature_blocks"] if active else None)
    common = {
        "brand_label": ISSUER,
        "intro_text": "This certifies that",
        "accent_color": "#C2410C",
        "orientation": "LANDSCAPE",
        "text_color": "#29231D",
        "font_family": "SERIF",
        "signature_blocks": signatories,
        "show_certificate_number": True,
        "show_hours": True,
        "schema_version": 2,
        "design": "CLASSIC",
        "is_active": True,
        "created_by_user_id": active["created_by_user_id"] if active else None,
    }
    bind.execute(
        sa.insert(templates),
        [
            {
                **common,
                "id": uuid.uuid4(),
                "version": latest + 1,
                "template_name": "Event participation",
                "kind": "EVENT",
                "certificate_title": _trim(
                    active["certificate_title"] if active else None,
                    60,
                    "Certificate of Participation",
                ),
                "participation_text": _trim(
                    active["participation_text"] if active else None,
                    200,
                    "for volunteering with Young Volunteers In Action in",
                ),
                "show_event_type": active["show_event_type"] if active else True,
                "show_event_date": active["show_event_date"] if active else True,
            },
            {
                **common,
                "id": uuid.uuid4(),
                "version": latest + 2,
                "template_name": "Badge recognition",
                "kind": "BADGE",
                "certificate_title": "Certificate of Recognition",
                "participation_text": "for earning the volunteer badge",
                "show_event_type": False,
                "show_event_date": False,
            },
        ],
    )
    op.create_check_constraint(
        "ck_event_certificate_template_kind", TEMPLATES, "kind IN ('EVENT', 'BADGE')"
    )
    op.create_check_constraint(
        "ck_event_certificate_template_design",
        TEMPLATES,
        "(schema_version = 1 AND design IS NULL) OR "
        "(schema_version = 2 AND design IN ('CLASSIC', 'MODERN'))",
    )
    op.create_check_constraint(
        "ck_event_certificate_template_active_schema",
        TEMPLATES,
        "schema_version = 2 OR NOT is_active",
    )
    op.create_index(
        "uq_event_certificate_template_active_kind",
        TEMPLATES,
        ["kind"],
        unique=True,
        postgresql_where=sa.text("is_active = true"),
    )

    # Certificates: readable code, CID key reference and stored PDF state.
    op.add_column("event_certificates", sa.Column("certificate_code", sa.String(24)))
    op.add_column(
        "event_certificates",
        sa.Column(
            "cid_hash_key_id", sa.String(16), server_default="jwt", nullable=False
        ),
    )
    op.add_column(
        "event_certificates",
        sa.Column("pdf_status", sa.String(10), server_default="LEGACY", nullable=False),
    )
    op.alter_column("event_certificates", "pdf_status", server_default="PENDING")
    op.add_column("event_certificates", sa.Column("pdf_sha256", sa.String(64)))
    op.add_column(
        "event_certificates",
        sa.Column("pdf_attempts", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "event_certificates",
        sa.Column("pdf_retry_at", sa.DateTime(timezone=True)),
    )
    certificates = sa.table(
        "event_certificates",
        sa.column("id", sa.Uuid()),
        sa.column("issued_at", sa.DateTime(timezone=True)),
        sa.column("certificate_code", sa.String()),
    )
    used: set[str] = set()
    rows = bind.execute(
        sa.select(certificates.c.id, certificates.c.issued_at).order_by(
            certificates.c.issued_at, certificates.c.id
        )
    ).all()
    for certificate_id, issued_at in rows:
        bind.execute(
            sa.update(certificates)
            .where(certificates.c.id == certificate_id)
            .values(certificate_code=_code(issued_at.year, used))
        )
    op.alter_column("event_certificates", "certificate_code", nullable=False)
    op.create_unique_constraint(
        "uq_event_certificate_code", "event_certificates", ["certificate_code"]
    )
    op.create_check_constraint(
        "ck_event_certificate_pdf_status",
        "event_certificates",
        "pdf_status IN ('PENDING', 'READY', 'LEGACY')",
    )
    op.create_check_constraint(
        "ck_event_certificate_pdf_ready",
        "event_certificates",
        "(pdf_status = 'READY') = (pdf_sha256 IS NOT NULL)",
    )
    op.create_check_constraint(
        "ck_event_certificate_pdf_sha256",
        "event_certificates",
        "pdf_sha256 IS NULL OR pdf_sha256 ~ '^[a-f0-9]{64}$'",
    )
    op.create_index(
        "ix_event_certificate_pdf_pending",
        "event_certificates",
        ["pdf_retry_at"],
        postgresql_where=sa.text("pdf_status = 'PENDING'"),
    )

    op.create_table(
        "event_certificate_documents",
        sa.Column(
            "certificate_id",
            sa.Uuid(),
            sa.ForeignKey("event_certificates.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "size_bytes > 0 AND size_bytes <= 5242880",
            name="ck_event_certificate_document_size",
        ),
        sa.CheckConstraint(
            "sha256 ~ '^[a-f0-9]{64}$'", name="ck_event_certificate_document_sha256"
        ),
    )

    op.execute("""
        INSERT INTO permissions (id, code, name, category, module, is_active)
        VALUES (gen_random_uuid(), 'certificates.revoke',
                'Revoke issued certificates', 'Events & Reports', 'certificates', true)
        ON CONFLICT (code) DO NOTHING
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.code = 'ADMIN' AND p.code = 'certificates.revoke'
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Restore a pre-migration backup: issued certificate codes, stored PDFs "
        "and schema 2 templates cannot be reversed without losing records."
    )
