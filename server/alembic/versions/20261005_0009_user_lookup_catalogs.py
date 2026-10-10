"""Add managed-user lookup catalogs and location hierarchy.

Revision ID: 20261005_0009
Revises: 20261005_0008
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261005_0009"
down_revision = "20261005_0008"
branch_labels = None
depends_on = None


def _named_table(name: str, *extra: sa.Column) -> None:
    op.create_table(
        name,
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        *extra,
    )


def upgrade() -> None:
    if not sa.inspect(op.get_bind()).has_table("countries"):
        _named_table("countries")
        op.create_index(
            "uq_countries_name_lower",
            "countries",
            [sa.text("lower(name)")],
            unique=True,
        )
    if not sa.inspect(op.get_bind()).has_table("organizations"):
        _named_table("organizations")
        op.create_index(
            "uq_organizations_name_lower",
            "organizations",
            [sa.text("lower(name)")],
            unique=True,
        )
    _named_table("dzongkhags")
    op.create_index(
        "uq_dzongkhags_name_lower", "dzongkhags", [sa.text("lower(name)")], unique=True
    )
    _named_table(
        "gewogs",
        sa.Column(
            "dzongkhag_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("dzongkhags.id", ondelete="RESTRICT"),
            nullable=False,
        ),
    )
    op.create_index("ix_gewogs_dzongkhag_id", "gewogs", ["dzongkhag_id"])
    op.create_index(
        "uq_gewogs_parent_name",
        "gewogs",
        ["dzongkhag_id", sa.text("lower(name)")],
        unique=True,
    )
    _named_table(
        "villages",
        sa.Column(
            "gewog_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("gewogs.id", ondelete="RESTRICT"),
            nullable=False,
        ),
    )
    op.create_index("ix_villages_gewog_id", "villages", ["gewog_id"])
    op.create_index(
        "uq_villages_parent_name",
        "villages",
        ["gewog_id", sa.text("lower(name)")],
        unique=True,
    )

    if "iso2" not in {
        c["name"] for c in sa.inspect(op.get_bind()).get_columns("countries")
    }:
        op.execute(
            "INSERT INTO countries (id, name) VALUES ('fa237b3e-72dc-437a-b057-4c9f7effaf4a', 'Bhutan')"
        )
    if "organization_type_id" not in {
        c["name"] for c in sa.inspect(op.get_bind()).get_columns("organizations")
    }:
        op.execute(
            "INSERT INTO organizations (id, name) VALUES ('1f7769c2-e7b3-47b8-b7a1-e50ba05be344', 'GCIT')"
        )
    op.execute(
        "INSERT INTO dzongkhags (id, name) VALUES ('59ab2c23-559c-494e-a6a8-1dc0ccdbfc94', 'Sarpang')"
    )
    op.execute(
        "INSERT INTO gewogs (id, name, dzongkhag_id) VALUES ('3dff93f2-a467-4384-9eab-73fd13102b91', 'Samtenling', '59ab2c23-559c-494e-a6a8-1dc0ccdbfc94')"
    )
    op.execute(
        "INSERT INTO villages (id, name, gewog_id) VALUES ('657c77a4-3f34-42db-8706-0fbdca907f77', 'Samtenthang', '3dff93f2-a467-4384-9eab-73fd13102b91')"
    )
    op.execute(
        """
        INSERT INTO volunteer_terms (id, name, description, duration_years)
        VALUES ('b03fdc94-2b84-45a8-a556-785994f0a404', '1 Year', 'One-year volunteer term.', 1)
        ON CONFLICT DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute(
        "DELETE FROM volunteer_terms WHERE id = 'b03fdc94-2b84-45a8-a556-785994f0a404'"
    )
    op.drop_table("villages")
    op.drop_table("gewogs")
    op.drop_table("dzongkhags")
    op.drop_table("organizations")
    op.drop_table("countries")
