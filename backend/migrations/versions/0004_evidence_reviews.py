from alembic import op
import sqlalchemy as sa


revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "research_evidence_reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("evidence_id", sa.Integer(), sa.ForeignKey("research_evidence.id"), nullable=False),
        sa.Column("verdict", sa.String(12), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("verdict IN ('agree', 'question', 'challenge')", name="ck_evidence_review_verdict"),
    )
    op.create_index("ix_research_evidence_reviews_evidence_id", "research_evidence_reviews", ["evidence_id"])


def downgrade():
    op.drop_table("research_evidence_reviews")
