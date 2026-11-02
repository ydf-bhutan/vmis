"""Structured organization addresses and private logo references."""

import sqlalchemy as sa

from alembic import op

revision = "20261031_0059"
down_revision = "20261031_0058"
branch_labels = depends_on = None

LOGOS = {
    "organizations": "logo_file_id",
    "organization_registration_requests": "logo_file_id",
    "profile_setup_drafts": "organization_logo_file_id",
    "coordinator_application_drafts": "organization_logo_file_id",
}


def upgrade() -> None:
    for table in ("organizations", "organization_registration_requests"):
        op.alter_column(table, "country_id", new_column_name="address_country_id")
        op.alter_column(table, "location_id", new_column_name="address_location_id")
        op.execute(
            sa.text(
                f"ALTER INDEX ix_{table}_country_id RENAME TO ix_{table}_address_country_id"
            )
        )
        # Historical notes are retained, but no longer an editable address source.
        op.alter_column(table, "address_text", new_column_name="legacy_address_text")
    for table, field in LOGOS.items():
        op.add_column(table, sa.Column(field, sa.Uuid(), nullable=True))
        op.create_foreign_key(
            f"fk_{table}_logo", table, "files", [field], ["id"], ondelete="RESTRICT"
        )
        op.create_index(f"ix_{table}_{field}", table, [field])
    # Retain unfinished legacy notes separately, and invalidate stale form versions.
    op.execute("""UPDATE profile_setup_drafts SET
        data = (CASE WHEN data->'organization' ? 'organizationAddress' THEN jsonb_set(data, '{legacyOrganizationAddress}', data->'organization'->'organizationAddress') ELSE data END) #- '{organization,organizationAddress}',
        version=version+1, updated_at=now()
        WHERE data->'organization' ? 'organizationAddress'""")
    op.execute("""UPDATE coordinator_application_drafts SET
        data = (CASE WHEN data ? 'organizationAddress' THEN jsonb_set(data, '{legacyOrganizationAddress}', data->'organizationAddress') ELSE data END) - 'organizationAddress',
        version=version+1, updated_at=now()
        WHERE data ? 'organizationAddress'""")


def downgrade() -> None:
    raise RuntimeError(
        "Organization logos and historical address notes require a verified backup for rollback"
    )
