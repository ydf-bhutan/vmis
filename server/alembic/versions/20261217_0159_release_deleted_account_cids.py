"""Release CIDs held by deleted accounts.

Email and username uniqueness ignores deleted accounts, but CID uniqueness spans
every profile, so a person whose account was deleted could register again yet
never save their CID ("This CID is already in use."). Account deletion now clears
the CID; this clears it for accounts deleted earlier. Issued certificates keep
their own keyed CID hash, so certificate CID checks are unaffected.

The cleared values are not kept anywhere, so the downgrade cannot restore them.
"""

from alembic import op

revision = "20261217_0159"
down_revision = "20261217_0158"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE user_profiles AS profile
        SET cid = NULL, cid_status = NULL
        FROM users
        WHERE users.id = profile.user_id
          AND users.deleted_at IS NOT NULL
          AND (profile.cid IS NOT NULL OR profile.cid_status IS NOT NULL)
        """
    )


def downgrade() -> None:
    # Data-only release; nothing to undo in the schema.
    pass
