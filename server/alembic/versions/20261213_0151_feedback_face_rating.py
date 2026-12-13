"""Seed a face rating at the top of the versioned system feedback form."""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "20261213_0151"
down_revision = "20261213_0150"
branch_labels = depends_on = None

forms = sa.table(
    "feedback_form_versions",
    sa.column("id", sa.Uuid()),
    sa.column("version", sa.Integer()),
    sa.column("status", sa.String()),
    sa.column("published_at", sa.DateTime(timezone=True)),
)
questions = sa.table(
    "feedback_questions",
    sa.column("id", sa.Uuid()),
    sa.column("form_version_id", sa.Uuid()),
    sa.column("question_key", sa.Uuid()),
    sa.column("question_type", sa.String()),
    sa.column("prompt", sa.Text()),
    sa.column("is_required", sa.Boolean()),
    sa.column("is_active", sa.Boolean()),
    sa.column("position", sa.Integer()),
    sa.column("text_limit", sa.Integer()),
    sa.column("metric_key", sa.String()),
    sa.column("config", sa.JSON(none_as_null=True)),
)


def seed_faces(rows: list[dict], seed_key: uuid.UUID) -> list[dict]:
    if any((row["config"] or {}).get("rating_style") == "FACES" for row in rows):
        return rows

    active_ratings = [
        row for row in rows if row["question_type"] == "RATING" and row["is_active"]
    ]
    primary = next(
        (row for row in active_ratings if row["metric_key"] == "OVERALL"), None
    )
    if primary is None and len(rows) >= 100:
        primary = next(iter(active_ratings), None)
        if primary is None:
            return rows
    if primary is None:
        primary = {
            "question_key": seed_key,
            "question_type": "RATING",
            "prompt": "How was your experience with VMIS today?",
            "is_required": False,
            "is_active": True,
            "text_limit": None,
            "metric_key": (
                None
                if any(row["metric_key"] == "OVERALL" for row in rows)
                else "OVERALL"
            ),
            "config": None,
        }
    remaining = [row for row in rows if row is not primary]
    face_rating = {
        **primary,
        "config": {**(primary["config"] or {}), "rating_style": "FACES"},
    }
    return [face_rating, *remaining]


def upgrade() -> None:
    connection = op.get_bind()
    active_forms = (
        connection.execute(
            sa.select(forms)
            .where(forms.c.status.in_(("PUBLISHED", "DRAFT")))
            .order_by(forms.c.status.desc())
            .with_for_update()
        )
        .mappings()
        .all()
    )
    if not any(form["status"] == "PUBLISHED" for form in active_forms):
        return
    version = connection.scalar(sa.select(sa.func.max(forms.c.version)))
    seed_key = uuid.uuid4()
    for form in active_forms:
        rows = [
            dict(row)
            for row in connection.execute(
                sa.select(questions)
                .where(questions.c.form_version_id == form["id"])
                .order_by(questions.c.position)
            ).mappings()
        ]
        seeded = seed_faces(rows, seed_key)
        if seeded is rows:
            continue

        version += 1
        form_id = uuid.uuid4()
        published = form["status"] == "PUBLISHED"
        connection.execute(
            forms.update().where(forms.c.id == form["id"]).values(status="ARCHIVED")
        )
        connection.execute(
            forms.insert().values(
                id=form_id,
                version=version,
                status=form["status"],
                published_at=sa.func.now() if published else None,
            )
        )
        connection.execute(
            questions.insert(),
            [
                {
                    **row,
                    "id": uuid.uuid4(),
                    "form_version_id": form_id,
                    "position": position,
                }
                for position, row in enumerate(seeded, 1)
            ],
        )


def downgrade() -> None:
    # Seeded versions may already have responses. Version and answer history is retained.
    pass
