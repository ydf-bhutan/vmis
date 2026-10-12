"""Merge framework and application migration histories.

Revision ID: 20261012_0028
Revises: 20261008_0013, 20261012_0027
"""

import sqlalchemy as sa

from alembic import op

revision = "20261012_0028"
down_revision = ("20261008_0013", "20261012_0027")
branch_labels = depends_on = None


def upgrade() -> None:
    db = op.get_bind()
    inspector = sa.inspect(db)
    # Archives retain original values, including rows outside current constraints.
    for table in ("gnh_pillars", "focus_areas"):
        if not inspector.has_table(f"legacy_{table}"):
            continue
        db.execute(
            sa.text(f"""INSERT INTO {table} (id, code, name, description)
            SELECT id, 'LEGACY_' || upper(replace(id::text, '-', '')), name,
                   left(description, 1500)
            FROM legacy_{table}
            WHERE length(btrim(name)) > 0
            ORDER BY created_at, id
            ON CONFLICT DO NOTHING""")
        )
    if inspector.has_table("legacy_sdgs"):
        db.execute(
            sa.text("""INSERT INTO sdgs (id, goal_number, name, description, is_active)
            SELECT id, number, name, left(description, 1500), is_active
            FROM legacy_sdgs
            WHERE number > 0 AND length(btrim(name)) > 0
            ORDER BY created_at, id
            ON CONFLICT DO NOTHING""")
        )
        db.execute(
            sa.text("""SELECT setval(pg_get_serial_sequence('sdgs', 'goal_number'),
            COALESCE((SELECT max(goal_number) FROM sdgs), 1),
            EXISTS (SELECT 1 FROM sdgs))""")
        )


def downgrade() -> None:
    # Imported records and historical archives must survive unmerging.
    pass
