"""Reconcile dashboard and registration histories without discarding legacy data."""

from uuid import uuid4

import sqlalchemy as sa

from alembic import op

revision = "20261007_0012"
down_revision = ("20261005_0011", "20261006_0007")
branch_labels = None
depends_on = None


def upgrade():
    db = op.get_bind()
    # Both branches added these fields. Preserve every value in a common representation.
    op.alter_column(
        "user_profiles",
        "marital_status",
        type_=sa.String(30),
        postgresql_using="marital_status::text",
    )
    op.alter_column("user_profiles", "qualification", type_=sa.String(255))
    op.alter_column("user_profiles", "first_name", nullable=True)
    op.alter_column("user_profiles", "last_name", nullable=True)
    db.execute(
        sa.text("""UPDATE user_profiles SET marital_status = CASE
        WHEN marital_status='PREFER_NOT_TO_SAY' THEN 'Prefer not to say'
        WHEN marital_status IN ('SINGLE','MARRIED','DIVORCED','WIDOWED','SEPARATED','OTHER') THEN initcap(marital_status)
        ELSE marital_status END""")
    )
    op.add_column("user_profiles", sa.Column("country_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_user_profiles_country",
        "user_profiles",
        "countries",
        ["country_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index("ix_user_profiles_country_id", "user_profiles", ["country_id"])
    op.create_index("ix_user_profiles_location_id", "user_profiles", ["location_id"])
    op.alter_column("volunteer_profiles", "volunteer_term", type_=sa.String(150))
    op.add_column(
        "volunteer_profiles", sa.Column("volunteer_term_id", sa.Uuid(), nullable=True)
    )
    op.create_foreign_key(
        "fk_volunteer_profiles_term",
        "volunteer_profiles",
        "volunteer_terms",
        ["volunteer_term_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_volunteer_profiles_volunteer_term_id",
        "volunteer_profiles",
        ["volunteer_term_id"],
    )

    # Keep development's catalog UUIDs when importing into registration's hierarchy.
    db.execute(
        sa.text("""INSERT INTO countries (id,iso2,iso3,numeric_code,name,structured_locations_enabled)
        VALUES ('fa237b3e-72dc-437a-b057-4c9f7effaf4a','BT','BTN','064','Bhutan',true)
        ON CONFLICT (iso2) DO NOTHING""")
    )
    country_id = db.scalar(sa.text("SELECT id FROM countries WHERE iso2='BT'"))
    type_ids = {}
    for level, (code, name) in enumerate(
        [("DZONGKHAG", "Dzongkhag"), ("GEWOG", "Gewog"), ("VILLAGE", "Village")], 1
    ):
        db.execute(
            sa.text("""INSERT INTO location_types (id,country_id,code,name,category,level_order,is_required)
            VALUES (:id,:country,:code,:name,:category,:level,:required) ON CONFLICT (country_id,code) DO NOTHING"""),
            {
                "id": uuid4(),
                "country": country_id,
                "code": code,
                "name": name,
                "category": "LOCALITY" if code == "VILLAGE" else "ADMINISTRATIVE",
                "level": {"DZONGKHAG": 10, "GEWOG": 20, "VILLAGE": 40}[code],
                "required": code == "DZONGKHAG",
            },
        )
        type_ids[code] = db.scalar(
            sa.text(
                "SELECT id FROM location_types WHERE country_id=:country AND code=:code"
            ),
            {"country": country_id, "code": code},
        )
    for parent, child in [("DZONGKHAG", "GEWOG"), ("GEWOG", "VILLAGE")]:
        db.execute(
            sa.text(
                "INSERT INTO location_type_parent_rules (parent_type_id,child_type_id) VALUES (:p,:c) ON CONFLICT DO NOTHING"
            ),
            {"p": type_ids[parent], "c": type_ids[child]},
        )
    mapping = {}
    for table, code, parent_column in [
        ("dzongkhags", "DZONGKHAG", None),
        ("gewogs", "GEWOG", "dzongkhag_id"),
        ("villages", "VILLAGE", "gewog_id"),
    ]:
        # Archives remain for recovery/downgrade; no ORM or route reads them.
        if not sa.inspect(db).has_table(table):
            continue
        for row in db.execute(
            sa.text(f'SELECT * FROM "{table}" ORDER BY id')
        ).mappings():
            parent = mapping.get(row[parent_column]) if parent_column else None
            existing = db.scalar(
                sa.text("""SELECT id FROM locations WHERE country_id=:country AND location_type_id=:type
                AND parent_id IS NOT DISTINCT FROM :parent AND lower(btrim(name))=lower(btrim(:name))"""),
                {
                    "country": country_id,
                    "type": type_ids[code],
                    "parent": parent,
                    "name": row["name"],
                },
            )
            location_id = existing or row["id"]
            if not existing:
                db.execute(
                    sa.text("""INSERT INTO locations (id,country_id,location_type_id,parent_id,name,is_active,created_at)
                    VALUES (:id,:country,:type,:parent,:name,:active,:created)"""),
                    {
                        "id": location_id,
                        "country": country_id,
                        "type": type_ids[code],
                        "parent": parent,
                        "name": row["name"],
                        "active": row["is_active"],
                        "created": row["created_at"],
                    },
                )
            mapping[row["id"]] = location_id
        op.rename_table(table, f"legacy_{table}")

    # GCIT was development's initial lookup. Imported legacy organizations retain IDs.
    other_id = db.scalar(
        sa.text("SELECT id FROM organization_types WHERE code='OTHER'")
    )
    if other_id is None:
        other_id = uuid4()
        db.execute(
            sa.text(
                "INSERT INTO organization_types (id,code,name) VALUES (:id,'OTHER','Other')"
            ),
            {"id": other_id},
        )
    if not db.scalar(
        sa.text("SELECT id FROM organizations WHERE lower(name)='gcit' LIMIT 1")
    ):
        db.execute(
            sa.text("""INSERT INTO organizations (id,organization_type_id,name)
            VALUES ('1f7769c2-e7b3-47b8-b7a1-e50ba05be344',:type,'GCIT')"""),
            {"type": other_id},
        )
    db.execute(
        sa.text("""UPDATE user_profiles p SET country_id=c.id FROM countries c
        WHERE lower(btrim(p.country))=lower(btrim(c.name)) AND p.country_id IS NULL""")
    )
    db.execute(
        sa.text("""UPDATE user_profiles p SET location_id=v.id FROM locations v
        JOIN location_types vt ON vt.id=v.location_type_id AND vt.code='VILLAGE'
        JOIN locations g ON g.id=v.parent_id JOIN locations d ON d.id=g.parent_id
        WHERE p.location_id IS NULL AND v.country_id=p.country_id
        AND lower(btrim(p.village))=lower(btrim(v.name)) AND lower(btrim(p.gewog))=lower(btrim(g.name))
        AND lower(btrim(p.dzongkhag))=lower(btrim(d.name))""")
    )
    db.execute(sa.text("""UPDATE user_profiles p SET country_id=l.country_id FROM locations l
        WHERE p.location_id=l.id AND p.country_id IS NULL"""))
    # Do not mark old declared organizations verified merely because they existed.
    db.execute(
        sa.text("""INSERT INTO organization_memberships (id,user_id,organization_id,status)
        SELECT gen_random_uuid(),p.user_id,o.id,'PENDING' FROM user_profiles p JOIN organizations o ON lower(btrim(o.name))=lower(btrim(p.organization))
        WHERE NOT EXISTS (SELECT 1 FROM organization_memberships m WHERE m.user_id=p.user_id AND m.status IN ('ACTIVE','PENDING'))
        AND (SELECT count(*) FROM organizations x WHERE lower(btrim(x.name))=lower(btrim(p.organization)))=1
        ON CONFLICT DO NOTHING""")
    )
    db.execute(
        sa.text("""INSERT INTO volunteer_profiles (id,user_id,skills,interests,volunteer_term)
        SELECT gen_random_uuid(),user_id,'[]'::jsonb,'[]'::jsonb,volunteer_term FROM user_profiles
        WHERE volunteer_term IS NOT NULL ON CONFLICT (user_id) DO NOTHING""")
    )
    db.execute(
        sa.text("""UPDATE volunteer_profiles p SET volunteer_term_id=t.id FROM volunteer_terms t
        WHERE lower(btrim(p.volunteer_term))=lower(btrim(t.name))""")
    )
    # Role names are unique on development; distinguish the two legitimate roles.
    db.execute(
        sa.text("UPDATE roles SET name='Coordinator (legacy)' WHERE code='COORDINATOR'")
    )


def downgrade():
    # Preserve imported rows and archives. This reverses only integration-owned DDL.
    for table in ("dzongkhags", "gewogs", "villages"):
        if sa.inspect(op.get_bind()).has_table(f"legacy_{table}"):
            op.rename_table(f"legacy_{table}", table)
    op.drop_index(
        "ix_volunteer_profiles_volunteer_term_id", table_name="volunteer_profiles"
    )
    op.drop_constraint(
        "fk_volunteer_profiles_term", "volunteer_profiles", type_="foreignkey"
    )
    op.drop_column("volunteer_profiles", "volunteer_term_id")
    op.drop_index("ix_user_profiles_location_id", table_name="user_profiles")
    op.drop_index("ix_user_profiles_country_id", table_name="user_profiles")
    op.drop_constraint("fk_user_profiles_country", "user_profiles", type_="foreignkey")
    op.drop_column("user_profiles", "country_id")
