"""Create or adopt the legacy Atlas schema."""
from alembic import context, op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    installed = set() if context.is_offline_mode() else set(sa.inspect(op.get_bind()).get_table_names())

    if 'documents' not in installed:
        op.create_table(
            'documents',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('title', sa.String(), nullable=False),
            sa.Column('content', sa.Text(), nullable=False),
            sa.Column('source', sa.String(), nullable=False),
            sa.Column('source_type', sa.String(), nullable=False),
            sa.Column('url', sa.String(), nullable=True),
            sa.Column('published_at', sa.DateTime(), nullable=True),
            sa.Column('ingested_at', sa.DateTime(), nullable=True),
            sa.PrimaryKeyConstraint('id'),
        )
        op.create_index(op.f('ix_documents_id'), 'documents', ['id'], unique=False)

    if 'entities' not in installed:
        op.create_table(
            'entities',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('name', sa.String(), nullable=False),
            sa.Column('entity_type', sa.String(), nullable=False),
            sa.PrimaryKeyConstraint('id'),
        )
        op.create_index(op.f('ix_entities_id'), 'entities', ['id'], unique=False)

    if 'entity_metrics' not in installed:
        op.create_table(
            'entity_metrics',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('entity_name', sa.String(), nullable=False),
            sa.Column('mentions', sa.Integer(), nullable=False),
            sa.Column('relationship_strength', sa.Integer(), nullable=False),
            sa.Column('influence_score', sa.Integer(), nullable=False),
            sa.Column('captured_at', sa.DateTime(), nullable=True),
            sa.PrimaryKeyConstraint('id'),
        )
        op.create_index(op.f('ix_entity_metrics_id'), 'entity_metrics', ['id'], unique=False)

    if 'trend_snapshots' not in installed:
        op.create_table(
            'trend_snapshots',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('snapshot_date', sa.Date(), nullable=False),
            sa.Column('entity_name', sa.String(), nullable=False),
            sa.Column('entity_type', sa.String(), nullable=False),
            sa.Column('mentions', sa.Integer(), nullable=False),
            sa.Column('influence_score', sa.Float(), nullable=False),
            sa.Column('relationship_count', sa.Integer(), nullable=False),
            sa.Column('theme', sa.String(), nullable=True),
            sa.Column('article_count', sa.Integer(), nullable=False),
            sa.Column('source_count', sa.Integer(), nullable=False),
            sa.Column('first_seen', sa.DateTime(), nullable=True),
            sa.Column('last_seen', sa.DateTime(), nullable=True),
            sa.PrimaryKeyConstraint('id'),
        )
        op.create_index(op.f('ix_trend_snapshots_entity_name'), 'trend_snapshots', ['entity_name'], unique=False)
        op.create_index(op.f('ix_trend_snapshots_id'), 'trend_snapshots', ['id'], unique=False)
        op.create_index(op.f('ix_trend_snapshots_snapshot_date'), 'trend_snapshots', ['snapshot_date'], unique=False)

    if 'document_entities' not in installed:
        op.create_table(
            'document_entities',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('document_id', sa.Integer(), nullable=False),
            sa.Column('entity_id', sa.Integer(), nullable=False),
            sa.ForeignKeyConstraint(['document_id'], ['documents.id']),
            sa.ForeignKeyConstraint(['entity_id'], ['entities.id']),
            sa.PrimaryKeyConstraint('id'),
        )
        op.create_index(op.f('ix_document_entities_id'), 'document_entities', ['id'], unique=False)
    if "trend_snapshots" in installed:
        installed_columns = {
            item["name"] for item in sa.inspect(op.get_bind()).get_columns("trend_snapshots")
        }
        for column in ("article_count", "source_count"):
            if column not in installed_columns:
                op.add_column(
                    "trend_snapshots",
                    sa.Column(column, sa.Integer(), nullable=False, server_default="0"),
                )


def downgrade():
    raise RuntimeError("The baseline includes pre-existing Atlas data and cannot be downgraded")
