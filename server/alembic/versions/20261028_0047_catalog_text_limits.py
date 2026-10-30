"""Align Categories & Frameworks names and descriptions without truncating data."""

import sqlalchemy as sa

from alembic import op

revision = "20261028_0047"
down_revision = "20261023_0046"
branch_labels = depends_on = None

# Historical snapshots: do not import mutable application constants here.
NAME_LIMIT = 255
DESCRIPTION_LIMIT = 10_000
NAME_COLUMNS = (
    ("event_types", "name", 100),
    ("skills", "name", 150),
    ("occupations", "name", 150),
    ("gnh_pillars", "name", 150),
    ("focus_areas", "name", 150),
    ("resource_categories", "name", 150),
    ("volunteer_terms", "name", 150),
    ("organization_types", "name", 100),
    ("recognition_levels", "name", 150),
    ("countries", "name", 150),
    ("location_types", "name", 100),
    ("locations", "name", 200),
    ("locations", "local_name", 200),
)
DESCRIPTION_CONSTRAINTS = (
    ("sdgs", 1500),
    ("gnh_pillars", 1500),
    ("focus_areas", 1500),
    ("qualifications", None),
    ("organization_types", None),
    ("resource_categories", None),
    ("volunteer_terms", None),
)


def assert_fits(table: str, column: str, limit: int) -> None:
    # Names/limits come only from the static allowlists above. Works in --sql mode
    # too, and refuses incompatible data rather than clipping or deleting it.
    op.execute(
        sa.text(f"""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM {table} WHERE length({column}) > {limit}) THEN
            RAISE EXCEPTION 'Cannot apply catalog text limits: {table}.{column} exceeds {limit} characters. Resolve oversized records first; no content was truncated.';
          END IF;
        END; $$;
    """)
    )


def upgrade() -> None:
    for table, old_limit in DESCRIPTION_CONSTRAINTS:
        if old_limit is None:
            assert_fits(table, "description", DESCRIPTION_LIMIT)
    for table, column, old_limit in NAME_COLUMNS:
        op.alter_column(
            table,
            column,
            existing_type=sa.String(old_limit),
            type_=sa.String(NAME_LIMIT),
            existing_nullable=column == "local_name",
        )
    for table, old_limit in DESCRIPTION_CONSTRAINTS:
        name = f"ck_{table}_description"
        if old_limit is not None:
            op.drop_constraint(name, table, type_="check")
        op.create_check_constraint(
            name,
            table,
            f"description IS NULL OR length(description) <= {DESCRIPTION_LIMIT}",
        )


def downgrade() -> None:
    # Preflight all narrower fields before changing any schema.
    for table, column, old_limit in NAME_COLUMNS:
        assert_fits(table, column, old_limit)
    for table, old_limit in DESCRIPTION_CONSTRAINTS:
        if old_limit is not None:
            assert_fits(table, "description", old_limit)
    for table, old_limit in DESCRIPTION_CONSTRAINTS:
        name = f"ck_{table}_description"
        op.drop_constraint(name, table, type_="check")
        if old_limit is not None:
            op.create_check_constraint(
                name,
                table,
                f"description IS NULL OR length(description) <= {old_limit}",
            )
    for table, column, old_limit in NAME_COLUMNS:
        op.alter_column(
            table,
            column,
            existing_type=sa.String(NAME_LIMIT),
            type_=sa.String(old_limit),
            existing_nullable=column == "local_name",
        )
