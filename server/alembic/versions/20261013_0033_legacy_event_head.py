"""Recognize databases migrated with the original event revision IDs.

Revision 20261013_0033 applied the same schema change as 20261014_0042
before the event revisions were renumbered to avoid collisions with the
application history. The original revision has already run on these databases,
so this compatibility node performs no DDL.
"""

revision = "20261013_0033"
down_revision = "20261014_0042"
branch_labels = depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
