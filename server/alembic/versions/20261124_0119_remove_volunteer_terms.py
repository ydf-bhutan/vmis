"""Remove the Volunteer Term catalog and its portfolio field."""

from alembic import op

revision = "20261124_0119"
down_revision = "20261124_0118"
branch_labels = depends_on = None


def upgrade() -> None:
    op.drop_column("user_portfolios", "volunteer_term_id")
    op.drop_table("volunteer_terms")
    op.execute(
        """DELETE FROM permissions
        WHERE module = 'volunteer_terms' OR code LIKE 'volunteer!_terms.%' ESCAPE '!'"""
    )


def downgrade() -> None:
    raise RuntimeError("Restore the pre-upgrade backup to recover Volunteer Terms.")
