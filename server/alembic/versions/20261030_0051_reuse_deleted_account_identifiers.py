"""Release deleted accounts' login identifiers while retaining their records."""

import sqlalchemy as sa

from alembic import op

revision = "20261030_0051"
down_revision = "20261029_0050"
branch_labels = depends_on = None


def _indexes(*, live_only: bool) -> None:
    for column in ("email", "username"):
        op.drop_index(f"ix_users_{column}", table_name="users")
        op.drop_index(f"uq_users_{column}_lower", table_name="users")
        op.create_index(f"ix_users_{column}", "users", [column], unique=not live_only)
        op.create_index(
            f"uq_users_{column}_lower",
            "users",
            [sa.text(f"lower({column})")],
            unique=True,
            **(
                {"postgresql_where": sa.text("deleted_at IS NULL")} if live_only else {}
            ),
        )


def upgrade() -> None:
    _indexes(live_only=True)


def downgrade() -> None:
    # Retained history can now share an identity with a new account. Never erase
    # or rename either account just to restore the former global uniqueness.
    for column in ("email", "username"):
        if op.get_bind().scalar(
            sa.text(
                f"SELECT EXISTS (SELECT 1 FROM users GROUP BY lower({column}) "
                "HAVING count(*) > 1)"
            )
        ):
            raise RuntimeError(
                "Cannot downgrade: retained accounts share login identifiers. "
                "Keep this revision to preserve account history."
            )
    _indexes(live_only=False)
