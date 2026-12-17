"""Add the Fretwork certificate design and drop old merge fields from statements.

Schema 2 templates may now use the FRETWORK design. Statements copied from the
old editor could still hold merge fields such as ``{{volunteer_cid}}``; the
fixed designs print text as written and never show a CID, so those fields and
their lead-in words ("bearing CID No.") are removed. Only templates are changed;
issued certificates keep their signed snapshots.
"""

import re

import sqlalchemy as sa

from alembic import op

revision = "20261217_0158"
down_revision = "20261217_0157"
branch_labels = None
depends_on = None

TEMPLATES = "event_certificate_template_versions"
CHECK = "ck_event_certificate_template_design"
FALLBACK = {
    "EVENT": "for volunteering with Young Volunteers In Action in",
    "BADGE": "for earning the volunteer badge",
}
PLACEHOLDER = re.compile(
    r"(?:\b(?:bearing|holding|with)\s+)?(?:\bCID\b\s*(?:No\.?|number)?\s*)?\{\{[^{}]*\}\}",
    re.IGNORECASE,
)


def _clean(text: str) -> str:
    cleaned = re.sub(r"\x00\s*[,;]?", " ", PLACEHOLDER.sub("\x00", text))
    cleaned = cleaned.replace("{{", "").replace("}}", "")
    return " ".join(cleaned.split()).strip(" ,;")


def upgrade() -> None:
    op.drop_constraint(CHECK, TEMPLATES, type_="check")
    op.create_check_constraint(
        CHECK,
        TEMPLATES,
        "(schema_version = 1 AND design IS NULL) OR "
        "(schema_version = 2 AND design IN ('CLASSIC', 'MODERN', 'FRETWORK'))",
    )
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            f"SELECT id, kind, participation_text FROM {TEMPLATES} "
            "WHERE schema_version = 2 AND (participation_text LIKE '%{{%' "
            "OR participation_text LIKE '%}}%')"
        )
    ).all()
    for row in rows:
        statement = _clean(row.participation_text or "")[:200]
        if len(statement) < 3:
            statement = FALLBACK.get(row.kind, FALLBACK["EVENT"])
        bind.execute(
            sa.text(
                f"UPDATE {TEMPLATES} SET participation_text = :statement WHERE id = :id"
            ),
            {"statement": statement, "id": row.id},
        )


def downgrade() -> None:
    bind = op.get_bind()
    in_use = bind.scalar(
        sa.text(f"SELECT count(*) FROM {TEMPLATES} WHERE design = 'FRETWORK'")
    )
    if in_use:
        raise RuntimeError(
            "Fretwork templates exist; change or delete them before downgrading."
        )
    op.drop_constraint(CHECK, TEMPLATES, type_="check")
    op.create_check_constraint(
        CHECK,
        TEMPLATES,
        "(schema_version = 1 AND design IS NULL) OR "
        "(schema_version = 2 AND design IN ('CLASSIC', 'MODERN'))",
    )
