"""Dedicated deletion permissions for geography master data."""

from uuid import uuid4

import sqlalchemy as sa

from alembic import op

revision = "20261008_0017"
down_revision = "20261008_0016"
branch_labels = depends_on = None


def upgrade():
    db = op.get_bind()
    for resource in ("countries", "types", "areas"):
        code = f"locations.{resource}.delete"
        db.execute(
            sa.text(
                "INSERT INTO permissions (id,code,name,description,category,module) VALUES (:id,:code,:name,:description,'Locations','locations') ON CONFLICT (code) DO UPDATE SET is_active=true"
            ),
            {
                "id": uuid4(),
                "code": code,
                "name": f"Delete {resource}",
                "description": f"Permanently delete unreferenced location {resource}.",
            },
        )
        db.execute(
            sa.text(
                "INSERT INTO role_permissions (role_id,permission_id) SELECT r.id,p.id FROM roles r CROSS JOIN permissions p WHERE r.code='ADMIN' AND p.code=:code ON CONFLICT DO NOTHING"
            ),
            {"code": code},
        )


def downgrade():
    # Preserve grants/audit history, but stop these permissions granting access.
    op.get_bind().execute(
        sa.text(
            "UPDATE permissions SET is_active=false WHERE code IN ('locations.countries.delete','locations.types.delete','locations.areas.delete')"
        )
    )
