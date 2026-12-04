"""Keep each EDGAR accession and record the origin of research revisions."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "edgar_filings",
        sa.Column("accession", sa.String(20), primary_key=True),
        sa.Column("cik", sa.Integer(), nullable=False),
        sa.Column("form", sa.String(5), nullable=False),
        sa.Column("filed", sa.Date(), nullable=False),
        sa.Column("period", sa.Date(), nullable=False),
        sa.Column("document_id", sa.Integer(), sa.ForeignKey("documents.id"), nullable=False, unique=True),
    )
    op.create_index("ix_edgar_filings_cik", "edgar_filings", ["cik"])
    op.add_column(
        "research_revisions",
        sa.Column("origin", sa.String(12), nullable=False, server_default="analyst"),
    )


def downgrade():
    op.drop_column("research_revisions", "origin")
    op.drop_table("edgar_filings")
