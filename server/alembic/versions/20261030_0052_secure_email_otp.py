"""Bound numeric email challenges and rotate credentials after verification."""

import sqlalchemy as sa

from alembic import op

revision = "20261030_0052"
down_revision = "20261030_0051"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_email_verifications_user_created",
        "email_verifications",
        ["user_id", "created_at"],
    )
    op.add_column(
        "users",
        sa.Column("auth_version", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_check_constraint("ck_users_auth_version", "users", "auth_version >= 0")
    op.add_column(
        "email_verifications",
        sa.Column("failed_attempts", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_check_constraint(
        "ck_email_verification_attempts",
        "email_verifications",
        "failed_attempts BETWEEN 0 AND 5",
    )
    # Old long-token challenges must never be interpreted as six-digit codes.
    op.execute(
        "UPDATE email_verifications SET consumed_at=now() WHERE consumed_at IS NULL"
    )
    op.create_index(
        "uq_email_verifications_open_user",
        "email_verifications",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("consumed_at IS NULL"),
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text("SELECT EXISTS (SELECT 1 FROM users WHERE auth_version > 0)")
    ):
        raise RuntimeError(
            "Cannot downgrade after email verification rotated account credentials"
        )
    op.drop_index(
        "ix_email_verifications_user_created", table_name="email_verifications"
    )
    op.drop_index("uq_email_verifications_open_user", table_name="email_verifications")
    op.drop_constraint(
        "ck_email_verification_attempts", "email_verifications", type_="check"
    )
    op.drop_column("email_verifications", "failed_attempts")
    op.drop_constraint("ck_users_auth_version", "users", type_="check")
    op.drop_column("users", "auth_version")
