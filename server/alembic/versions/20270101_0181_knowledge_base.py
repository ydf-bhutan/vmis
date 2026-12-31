"""Add the Knowledge Base: documents, versions, searchable text and background jobs.

"Manage the knowledge base" is a new permission, given only to Administrator.
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20270101_0181"
down_revision = "20261231_0180"
branch_labels = depends_on = None

CODE = "knowledge.administer"


def timestamp(name: str, *, now: bool = False) -> sa.Column:
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        server_default=sa.func.now() if now else None,
        nullable=not now,
    )


def user(name: str) -> sa.Column:
    return sa.Column(
        name, sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


def upgrade() -> None:
    op.create_table(
        "knowledge_documents",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("category", sa.String(30), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), server_default="DRAFT", nullable=False),
        sa.Column(
            "access_all", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("review_date", sa.Date()),
        sa.Column("published_version_id", sa.Uuid()),
        timestamp("published_at"),
        user("created_by_user_id"),
        user("updated_by_user_id"),
        timestamp("created_at", now=True),
        timestamp("updated_at", now=True),
        timestamp("deleted_at"),
        sa.CheckConstraint(
            "category IN ('ABOUT','POLICIES','PROCEDURES','PROGRAMMES','OTHER')",
            name="ck_knowledge_documents_category",
        ),
        sa.CheckConstraint(
            "kind IN ('FILE','ARTICLE')", name="ck_knowledge_documents_kind"
        ),
        sa.CheckConstraint(
            "status IN ('DRAFT','PUBLISHED','ARCHIVED')",
            name="ck_knowledge_documents_status",
        ),
    )
    op.create_index(
        "ix_knowledge_documents_status_updated",
        "knowledge_documents",
        ["status", "updated_at"],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "knowledge_document_roles",
        sa.Column(
            "document_id",
            sa.Uuid(),
            sa.ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "role_id",
            sa.Uuid(),
            sa.ForeignKey("roles.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
    )
    op.create_table(
        "knowledge_versions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "document_id",
            sa.Uuid(),
            sa.ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column(
            "file_id",
            sa.Uuid(),
            sa.ForeignKey("files.id", ondelete="RESTRICT"),
            unique=True,
        ),
        sa.Column("source_text", sa.Text()),
        sa.Column("checksum_sha256", sa.String(64), nullable=False, index=True),
        sa.Column("status", sa.String(20), server_default="PROCESSING", nullable=False),
        sa.Column("error_code", sa.String(50)),
        sa.Column(
            "warnings",
            postgresql.JSONB(),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("page_count", sa.Integer()),
        sa.Column("reader_version", sa.Integer()),
        user("created_by_user_id"),
        timestamp("created_at", now=True),
        timestamp("processed_at"),
        sa.UniqueConstraint(
            "document_id", "number", name="uq_knowledge_version_number"
        ),
        sa.CheckConstraint(
            "(file_id IS NULL) <> (source_text IS NULL)",
            name="ck_knowledge_versions_source",
        ),
        sa.CheckConstraint(
            "status IN ('PROCESSING','READY','FAILED')",
            name="ck_knowledge_versions_status",
        ),
        sa.CheckConstraint(
            "(status = 'FAILED') = (error_code IS NOT NULL)",
            name="ck_knowledge_versions_error",
        ),
    )
    op.create_foreign_key(
        "fk_knowledge_documents_published_version",
        "knowledge_documents",
        "knowledge_versions",
        ["published_version_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_table(
        "knowledge_sections",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "version_id",
            sa.Uuid(),
            sa.ForeignKey("knowledge_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("headings", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("page_start", sa.Integer()),
        sa.Column("page_end", sa.Integer()),
        sa.UniqueConstraint("version_id", "position", name="uq_knowledge_section"),
    )
    op.create_table(
        "knowledge_chunks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "section_id",
            sa.Uuid(),
            sa.ForeignKey("knowledge_sections.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "version_id",
            sa.Uuid(),
            sa.ForeignKey("knowledge_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False, index=True),
        sa.Column(
            "search",
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('english'::regconfig, content)", persisted=True),
            nullable=False,
        ),
        sa.Column("word_count", sa.Integer(), nullable=False),
        sa.Column("embedding", postgresql.ARRAY(sa.REAL())),
        sa.Column("embedding_model", sa.String(100)),
        sa.UniqueConstraint("version_id", "position", name="uq_knowledge_chunk"),
        sa.CheckConstraint(
            "(embedding IS NULL) = (embedding_model IS NULL)",
            name="ck_knowledge_chunks_embedding",
        ),
    )
    op.create_index(
        "ix_knowledge_chunks_search",
        "knowledge_chunks",
        ["search"],
        postgresql_using="gin",
    )
    op.create_table(
        "knowledge_jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column(
            "document_id",
            sa.Uuid(),
            sa.ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "version_id",
            sa.Uuid(),
            sa.ForeignKey("knowledge_versions.id", ondelete="CASCADE"),
        ),
        sa.Column("status", sa.String(20), server_default="PENDING", nullable=False),
        sa.Column(
            "generation", sa.Integer(), server_default=sa.text("1"), nullable=False
        ),
        sa.Column(
            "attempts", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
        sa.Column("lease_token", sa.Uuid()),
        timestamp("lease_until"),
        timestamp("next_attempt_at", now=True),
        sa.Column("last_error", sa.String(50)),
        timestamp("created_at", now=True),
        timestamp("updated_at", now=True),
        sa.CheckConstraint(
            "kind IN ('PROCESS','INDEX')", name="ck_knowledge_jobs_kind"
        ),
        sa.CheckConstraint(
            "(kind = 'PROCESS') = (version_id IS NOT NULL)",
            name="ck_knowledge_jobs_target",
        ),
        sa.CheckConstraint(
            "status IN ('PENDING','RUNNING','DONE','FAILED')",
            name="ck_knowledge_jobs_status",
        ),
        sa.CheckConstraint(
            "(lease_token IS NULL) = (lease_until IS NULL)",
            name="ck_knowledge_jobs_lease",
        ),
    )
    op.create_index(
        "uq_knowledge_jobs_process",
        "knowledge_jobs",
        ["version_id"],
        unique=True,
        postgresql_where=sa.text("kind = 'PROCESS'"),
    )
    op.create_index(
        "uq_knowledge_jobs_index",
        "knowledge_jobs",
        ["document_id"],
        unique=True,
        postgresql_where=sa.text("kind = 'INDEX'"),
    )
    op.create_index(
        "ix_knowledge_jobs_due",
        "knowledge_jobs",
        ["next_attempt_at"],
        postgresql_where=sa.text("status IN ('PENDING','RUNNING')"),
    )
    connection = op.get_bind()
    connection.execute(
        sa.text("""
            INSERT INTO permissions (id, code, name, description, category, module, is_active)
            VALUES (gen_random_uuid(), :code, 'Manage the knowledge base',
                'Add, publish, archive and delete the documents Vimo answers from, and choose who gets answers from them.',
                'Content', 'knowledge', true)
        """),
        {"code": CODE},
    )
    connection.execute(
        sa.text("""
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.id, p.id FROM roles r JOIN permissions p ON p.code = :code
            WHERE r.code = 'ADMIN'
        """),
        {"code": CODE},
    )


def downgrade() -> None:
    connection = op.get_bind()
    connection.execute(
        sa.text("""
            DELETE FROM role_permissions
            WHERE permission_id IN (SELECT id FROM permissions WHERE code = :code)
        """),
        {"code": CODE},
    )
    connection.execute(
        sa.text("DELETE FROM permissions WHERE code = :code"), {"code": CODE}
    )
    op.drop_table("knowledge_jobs")
    op.drop_table("knowledge_chunks")
    op.drop_table("knowledge_sections")
    op.drop_constraint(
        "fk_knowledge_documents_published_version",
        "knowledge_documents",
        type_="foreignkey",
    )
    op.drop_table("knowledge_versions")
    op.drop_table("knowledge_document_roles")
    op.drop_table("knowledge_documents")
