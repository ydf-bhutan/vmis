"""Tie credited hours and issued certificates to their exact registration."""

from alembic import op

revision = "20261113_0095"
down_revision = "20261113_0094"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_event_registration_identity",
        "event_registrations",
        ["id", "event_id", "volunteer_user_id"],
    )
    for table, name in (
        ("service_hour_records", "fk_service_hour_registration_identity"),
        ("event_certificates", "fk_certificate_registration_identity"),
    ):
        op.create_foreign_key(
            name,
            table,
            "event_registrations",
            ["registration_id", "event_id", "volunteer_user_id"],
            ["id", "event_id", "volunteer_user_id"],
            ondelete="RESTRICT",
        )


def downgrade() -> None:
    op.drop_constraint(
        "fk_certificate_registration_identity", "event_certificates", type_="foreignkey"
    )
    op.drop_constraint(
        "fk_service_hour_registration_identity",
        "service_hour_records",
        type_="foreignkey",
    )
    op.drop_constraint(
        "uq_event_registration_identity", "event_registrations", type_="unique"
    )
