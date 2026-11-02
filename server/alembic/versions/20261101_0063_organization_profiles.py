"""Add organization profiles and explicit private registration certificates.

Historical supporting documents and unknown registration declarations are retained.
Deploy with the matching API/client. This migration does not infer legal status.
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

from alembic import op

revision = "20261101_0063"
down_revision = "20261101_0062"
branch_labels = depends_on = None


def upgrade() -> None:
    for table, prefix in (
        ("organizations", "organizations"),
        ("organization_registration_requests", "org_requests"),
    ):
        for name, kind in (
            ("year_of_establishment", sa.Integer()),
            ("acronym", sa.String(50)),
            ("website_url", sa.String(2048)),
            ("vision", sa.Text()),
            ("mission", sa.Text()),
            ("registration_status", sa.String(20)),
            ("registration_exemption_reason", sa.String(1000)),
            ("registration_certificate_file_id", pg.UUID(as_uuid=True)),
        ):
            op.add_column(table, sa.Column(name, kind, nullable=True))
        op.create_foreign_key(
            f"fk_{prefix}_registration_certificate",
            table,
            "files",
            ["registration_certificate_file_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        op.create_index(
            f"ix_{prefix}_registration_certificate",
            table,
            ["registration_certificate_file_id"],
        )
        checks = {
            "establishment_year": "year_of_establishment BETWEEN 1000 AND 9999",
            "acronym": "acronym IS NULL OR length(btrim(acronym)) > 0",
            "website": "website_url IS NULL OR website_url ~* '^https?://[^[:space:]]+$'",
            "vision": "vision IS NULL OR length(btrim(vision)) BETWEEN 1 AND 10000",
            "mission": "mission IS NULL OR length(btrim(mission)) BETWEEN 1 AND 10000",
            "registration_status": "registration_status IS NULL OR registration_status IN ('REGISTERED','NOT_REGISTERED','EXEMPT')",
            "registration_evidence": (
                "COALESCE((registration_status = 'REGISTERED' AND registration_certificate_file_id IS NOT NULL AND registration_exemption_reason IS NULL) OR "
                "(registration_status = 'EXEMPT' AND registration_certificate_file_id IS NULL AND registration_number IS NULL AND registration_exemption_reason IS NOT NULL AND length(btrim(registration_exemption_reason)) > 0) OR "
                "(registration_status = 'NOT_REGISTERED' AND registration_certificate_file_id IS NULL AND registration_number IS NULL AND registration_exemption_reason IS NULL) OR "
                "(registration_status IS NULL AND registration_certificate_file_id IS NULL AND registration_exemption_reason IS NULL), false)"
            ),
        }
        for name, sql in checks.items():
            op.create_check_constraint(f"ck_{prefix}_{name}", table, sql)

    # Vision/mission can each contain 10,000 Unicode characters; retain bounded drafts.
    for table, constraint in (
        ("profile_setup_drafts", "ck_profile_setup_draft_data"),
        ("coordinator_application_drafts", "ck_coordinator_draft_data"),
    ):
        op.drop_constraint(constraint, table, type_="check")
        op.create_check_constraint(
            constraint,
            table,
            "jsonb_typeof(data) = 'object' AND octet_length(data::text) <= 131072",
        )


def downgrade() -> None:
    raise RuntimeError(
        "Restore a verified backup; organization profiles, registration declarations and certificate evidence must not be discarded."
    )
