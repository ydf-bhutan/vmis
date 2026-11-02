"""Remove profile organization geography from persisted drafts."""

from alembic import op

revision = "20261031_0057"
down_revision = "20261030_0056"
branch_labels = depends_on = None

CONSTRAINT = "ck_profile_setup_draft_no_org_geography"
EXPRESSION = "NOT (COALESCE(data->'organization', '{}'::jsonb) ?| ARRAY['country','countryCode','dzongkhag','gewog','chiwog'])"


def upgrade() -> None:
    # Preserve personal geography and all organization details; invalidate open
    # stale editors so they cannot silently restore the removed fields.
    op.execute("""
        UPDATE profile_setup_drafts
        SET data = jsonb_set(data, '{organization}',
                (data->'organization') - ARRAY['country','countryCode','dzongkhag','gewog','chiwog']),
            version = version + 1, updated_at = now()
        WHERE (data->'organization') ?| ARRAY['country','countryCode','dzongkhag','gewog','chiwog']
    """)
    op.create_check_constraint(CONSTRAINT, "profile_setup_drafts", EXPRESSION)


def downgrade() -> None:
    # Removed search filters cannot be reconstructed; no canonical data is lost.
    op.drop_constraint(CONSTRAINT, "profile_setup_drafts", type_="check")
