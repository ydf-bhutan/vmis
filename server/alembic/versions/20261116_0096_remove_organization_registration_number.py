"""Remove organization registration numbers from records and saved drafts.

This irreversibly discards existing numbers. Back up the target before upgrading.
"""

from alembic import op

revision = "20261116_0096"
down_revision = "20261113_0095"
branch_labels = depends_on = None

EVIDENCE_CHECK = (
    "COALESCE((registration_status = 'REGISTERED' AND registration_certificate_file_id IS NOT NULL AND registration_exemption_reason IS NULL) OR "
    "(registration_status = 'EXEMPT' AND registration_certificate_file_id IS NULL AND registration_exemption_reason IS NOT NULL AND length(btrim(registration_exemption_reason)) > 0) OR "
    "(registration_status = 'NOT_REGISTERED' AND registration_certificate_file_id IS NULL AND registration_exemption_reason IS NULL) OR "
    "(registration_status IS NULL AND registration_certificate_file_id IS NULL AND registration_exemption_reason IS NULL), false)"
)


def upgrade() -> None:
    for table, prefix in (
        ("organizations", "organizations"),
        ("organization_registration_requests", "org_requests"),
    ):
        op.drop_constraint(f"ck_{prefix}_registration_evidence", table, type_="check")
        op.create_check_constraint(
            f"ck_{prefix}_registration_evidence", table, EVIDENCE_CHECK
        )
    op.drop_index("uq_organizations_registration", table_name="organizations")
    op.drop_column("organizations", "registration_number")
    op.drop_column("organization_registration_requests", "registration_number")
    op.execute(
        "UPDATE coordinator_application_drafts SET data = data - 'referenceNumber' WHERE data ? 'referenceNumber'"
    )
    op.execute(
        "UPDATE profile_setup_drafts SET data = jsonb_set(data, '{organization}', (data->'organization') - 'referenceNumber') WHERE jsonb_typeof(data->'organization') = 'object' AND (data->'organization') ? 'referenceNumber'"
    )


def downgrade() -> None:
    raise RuntimeError(
        "Restore a verified backup; removed registration numbers cannot be recovered by downgrade."
    )
