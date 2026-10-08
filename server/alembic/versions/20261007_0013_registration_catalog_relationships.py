"""Managed registration choices and country-consistent location relationships."""

from uuid import uuid4

import sqlalchemy as sa

from alembic import op

revision = "20261007_0013"
down_revision = "20261007_0012"
branch_labels = depends_on = None


def upgrade():
    db = op.get_bind()
    op.create_table(
        "qualifications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("length(btrim(name)) > 0", name="ck_qualifications_name"),
    )
    op.create_index(
        "uq_qualifications_name_lower",
        "qualifications",
        [sa.text("lower(btrim(name))")],
        unique=True,
    )
    names = [
        "Primary education",
        "Lower secondary education",
        "Middle secondary education",
        "Higher secondary education",
        "Certificate or diploma",
        "Bachelor's degree",
        "Postgraduate degree",
        "Other",
    ]
    names.extend(
        db.scalars(
            sa.text(
                "SELECT DISTINCT btrim(qualification) FROM user_profiles WHERE qualification IS NOT NULL AND length(btrim(qualification)) > 0 ORDER BY 1"
            )
        ).all()
    )
    for name in names:
        db.execute(
            sa.text(
                "INSERT INTO qualifications (id,name) VALUES (:id,:name) ON CONFLICT DO NOTHING"
            ),
            {"id": uuid4(), "name": name},
        )
    op.add_column("user_profiles", sa.Column("qualification_id", sa.Uuid()))
    op.create_foreign_key(
        "fk_user_profiles_qualification",
        "user_profiles",
        "qualifications",
        ["qualification_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_user_profiles_qualification_id", "user_profiles", ["qualification_id"]
    )
    db.execute(
        sa.text(
            "UPDATE user_profiles p SET qualification_id=q.id FROM qualifications q WHERE lower(btrim(p.qualification))=lower(btrim(q.name))"
        )
    )
    for table, constraint in [
        ("organizations", "fk_organizations_location_country"),
        ("organization_registration_requests", "fk_org_requests_location_country"),
    ]:
        op.add_column(table, sa.Column("country_id", sa.Uuid()))
        op.create_foreign_key(
            f"fk_{table}_country",
            table,
            "countries",
            ["country_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        op.create_index(f"ix_{table}_country_id", table, ["country_id"])
        db.execute(
            sa.text(
                f"UPDATE {table} o SET country_id=l.country_id FROM locations l WHERE o.location_id=l.id"
            )
        )
        op.create_foreign_key(
            constraint,
            table,
            "locations",
            ["location_id", "country_id"],
            ["id", "country_id"],
            ondelete="RESTRICT",
        )
    db.execute(
        sa.text(
            "UPDATE user_profiles p SET country_id=l.country_id FROM locations l WHERE p.location_id=l.id AND p.country_id IS NULL"
        )
    )
    op.create_foreign_key(
        "fk_user_profiles_location_country",
        "user_profiles",
        "locations",
        ["location_id", "country_id"],
        ["id", "country_id"],
        ondelete="RESTRICT",
    )
    op.drop_index("uq_organizations_identity", table_name="organizations")
    op.create_index(
        "uq_organizations_identity",
        "organizations",
        [
            "organization_type_id",
            "country_id",
            "location_id",
            sa.text("lower(btrim(name))"),
        ],
        unique=True,
        postgresql_nulls_not_distinct=True,
    )
    op.drop_index(
        "uq_org_requests_active", table_name="organization_registration_requests"
    )
    op.create_index(
        "uq_org_requests_active",
        "organization_registration_requests",
        [
            "applicant_user_id",
            "organization_type_id",
            "country_id",
            "location_id",
            sa.text("lower(btrim(organization_name))"),
        ],
        unique=True,
        postgresql_nulls_not_distinct=True,
        postgresql_where=sa.text("status IN ('PENDING','REVISION_REQUIRED')"),
    )
    for action in ["read", "create", "update", "deactivate"]:
        code = f"qualifications.{action}"
        db.execute(
            sa.text(
                "INSERT INTO permissions (id,code,name,description,category,module) VALUES (:id,:code,:name,:description,'Qualifications','qualifications') ON CONFLICT (code) DO UPDATE SET is_active=true"
            ),
            {
                "id": uuid4(),
                "code": code,
                "name": f"Manage qualifications: {action}",
                "description": f"Manage qualifications: {action}",
            },
        )
        db.execute(
            sa.text(
                "INSERT INTO role_permissions (role_id,permission_id) SELECT r.id,p.id FROM roles r CROSS JOIN permissions p WHERE r.code='ADMIN' AND p.code=:code ON CONFLICT DO NOTHING"
            ),
            {"code": code},
        )


def downgrade():
    db = op.get_bind()
    # Freeze current labels before dropping the canonical relation.
    db.execute(
        sa.text(
            "UPDATE user_profiles p SET qualification=q.name FROM qualifications q WHERE p.qualification_id=q.id"
        )
    )
    op.drop_constraint(
        "fk_user_profiles_location_country", "user_profiles", type_="foreignkey"
    )
    op.drop_index(
        "uq_org_requests_active", table_name="organization_registration_requests"
    )
    op.drop_index("uq_organizations_identity", table_name="organizations")
    # Downgrade refuses conflicting old identities rather than deleting records.
    op.create_index(
        "uq_organizations_identity",
        "organizations",
        ["organization_type_id", "location_id", sa.text("lower(btrim(name))")],
        unique=True,
        postgresql_nulls_not_distinct=True,
    )
    op.create_index(
        "uq_org_requests_active",
        "organization_registration_requests",
        [
            "applicant_user_id",
            "organization_type_id",
            "location_id",
            sa.text("lower(btrim(organization_name))"),
        ],
        unique=True,
        postgresql_nulls_not_distinct=True,
        postgresql_where=sa.text("status IN ('PENDING','REVISION_REQUIRED')"),
    )
    for table, constraint in [
        ("organizations", "fk_organizations_location_country"),
        ("organization_registration_requests", "fk_org_requests_location_country"),
    ]:
        op.drop_constraint(constraint, table, type_="foreignkey")
        op.drop_index(f"ix_{table}_country_id", table_name=table)
        op.drop_constraint(f"fk_{table}_country", table, type_="foreignkey")
        op.drop_column(table, "country_id")
    op.drop_index("ix_user_profiles_qualification_id", table_name="user_profiles")
    op.drop_constraint(
        "fk_user_profiles_qualification", "user_profiles", type_="foreignkey"
    )
    op.drop_column("user_profiles", "qualification_id")
    op.drop_table("qualifications")
    # Leave RBAC codes available but inactive so historical role configuration is retained.
    db.execute(
        sa.text("UPDATE permissions SET is_active=false WHERE module='qualifications'")
    )
