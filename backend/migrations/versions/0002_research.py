"""Store versioned investigations and cited dependencies."""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'research_cases',
        sa.Column('slug', sa.String(length=80), nullable=False),
        sa.PrimaryKeyConstraint('slug'),
    )

    op.create_table(
        'research_revisions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('case_slug', sa.String(length=80), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('fingerprint', sa.String(length=64), nullable=False),
        sa.Column('as_of', sa.Date(), nullable=False),
        sa.Column('title', sa.String(length=160), nullable=False),
        sa.Column('question', sa.Text(), nullable=False),
        sa.Column('hypothesis', sa.Text(), nullable=False),
        sa.Column('assumptions', sa.JSON(), nullable=False),
        sa.Column('unknowns', sa.JSON(), nullable=False),
        sa.Column('anchor_id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['anchor_id'], ['entities.id']),
        sa.ForeignKeyConstraint(['case_slug'], ['research_cases.slug']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('case_slug', 'fingerprint', name='uq_research_revision_fingerprint'),
        sa.UniqueConstraint('case_slug', 'version', name='uq_research_revision_version'),
    )

    op.create_table(
        'research_dependencies',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('revision_id', sa.Integer(), nullable=False),
        sa.Column('consumer_id', sa.Integer(), nullable=False),
        sa.Column('supplier_id', sa.Integer(), nullable=False),
        sa.Column('scope', sa.String(length=160), nullable=False),
        sa.Column('channel', sa.String(length=80), nullable=False),
        sa.Column('state', sa.String(length=12), nullable=False),
        sa.CheckConstraint("state IN ('reported', 'planned')", name='ck_research_dependency_state'),
        sa.CheckConstraint('consumer_id <> supplier_id', name='ck_research_dependency_distinct_entities'),
        sa.ForeignKeyConstraint(['consumer_id'], ['entities.id']),
        sa.ForeignKeyConstraint(['revision_id'], ['research_revisions.id']),
        sa.ForeignKeyConstraint(['supplier_id'], ['entities.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('revision_id', 'consumer_id', 'supplier_id', 'scope', name='uq_research_dependency'),
    )

    op.create_table(
        'research_evidence',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('dependency_id', sa.Integer(), nullable=False),
        sa.Column('document_id', sa.Integer(), nullable=False),
        sa.Column('excerpt_start', sa.Integer(), nullable=False),
        sa.Column('excerpt_end', sa.Integer(), nullable=False),
        sa.Column('locator', sa.String(length=160), nullable=False),
        sa.Column('stance', sa.String(length=12), nullable=False),
        sa.Column('note', sa.Text(), nullable=False),
        sa.CheckConstraint("stance IN ('supports', 'qualifies', 'contradicts')", name='ck_research_evidence_stance'),
        sa.CheckConstraint('excerpt_start >= 0 AND excerpt_end > excerpt_start', name='ck_research_evidence_span'),
        sa.ForeignKeyConstraint(['dependency_id'], ['research_dependencies.id']),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('dependency_id', 'document_id', 'excerpt_start', 'excerpt_end', name='uq_research_evidence_span'),
    )
    op.create_index('ix_research_evidence_document_id', 'research_evidence', ['document_id'], unique=False)


def downgrade():
    op.drop_table("research_evidence")
    op.drop_table("research_dependencies")
    op.drop_table("research_revisions")
    op.drop_table("research_cases")
