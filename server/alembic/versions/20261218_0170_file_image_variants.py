"""Background WebP display variants for attached inline images."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261218_0170"
down_revision = "20261218_0169"
branch_labels = depends_on = None

STATUSES = ("PENDING", "PROCESSING", "READY", "SKIPPED", "FAILED")


def upgrade() -> None:
    op.create_table(
        "file_image_variants",
        sa.Column(
            "file_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("files.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "status",
            sa.Enum(
                *STATUSES,
                name="file_image_variant_status",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
            server_default="PENDING",
        ),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "available_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("lease_token", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_code", sa.String(64), nullable=True),
        sa.Column("object_key", sa.String(1100), nullable=True),
        sa.Column("mime_type", sa.String(150), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("etag", sa.String(255), nullable=True),
        sa.Column("version_id", sa.String(255), nullable=True),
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
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("attempts >= 0", name="ck_file_image_variants_attempts"),
        sa.CheckConstraint(
            "status <> 'READY' OR (object_key IS NOT NULL AND etag IS NOT NULL "
            "AND mime_type IS NOT NULL AND size_bytes > 0 AND width > 0 "
            "AND height > 0 AND completed_at IS NOT NULL)",
            name="ck_file_image_variants_ready",
        ),
    )
    op.create_index(
        "ix_file_image_variants_due",
        "file_image_variants",
        ["available_at"],
        postgresql_where=sa.text("status IN ('PENDING','PROCESSING')"),
    )
    # Backfill: queue every attached, verified inline raster image.
    op.execute(
        """
        INSERT INTO file_image_variants (file_id)
        SELECT id FROM files
        WHERE status = 'READY'
          AND deleted_at IS NULL
          AND NOT is_temporary
          AND purpose IN (
            'BADGE_ARTWORK', 'USER_AVATAR', 'ORGANIZATION_LOGO',
            'COORDINATOR_PUBLIC_PORTRAIT'
          )
          AND detected_mime_type IN ('image/jpeg', 'image/png', 'image/webp')
        ON CONFLICT DO NOTHING
        """
    )


def downgrade() -> None:
    # Generated objects are left in storage; they are unreferenced after downgrade.
    op.drop_index("ix_file_image_variants_due", table_name="file_image_variants")
    op.drop_table("file_image_variants")
