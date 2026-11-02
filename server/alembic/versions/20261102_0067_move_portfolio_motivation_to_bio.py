"""Seed personal profile bios from the former profile motivation field."""

from alembic import op

revision = "20261102_0067"
down_revision = "20261102_0066"
branch_labels = depends_on = None


def upgrade() -> None:
    # Keep the legacy motivation column intact, and only use it to seed an empty bio.
    op.execute(
        """
        INSERT INTO user_profiles (user_id, bio)
        SELECT portfolio.user_id, portfolio.motivation
        FROM user_portfolios AS portfolio
        LEFT JOIN user_profiles AS profile ON profile.user_id = portfolio.user_id
        WHERE profile.user_id IS NULL
          AND NULLIF(BTRIM(portfolio.motivation), '') IS NOT NULL
        """
    )
    op.execute(
        """
        UPDATE user_profiles AS profile
        SET bio = portfolio.motivation
        FROM user_portfolios AS portfolio
        WHERE profile.user_id = portfolio.user_id
          AND NULLIF(BTRIM(profile.bio), '') IS NULL
          AND NULLIF(BTRIM(portfolio.motivation), '') IS NOT NULL
        """
    )


def downgrade() -> None:
    # Bio is user-editable after this migration; reverse-copying could overwrite it.
    pass
