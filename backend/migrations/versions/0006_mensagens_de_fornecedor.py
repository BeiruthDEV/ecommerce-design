"""mensagens de fornecedor e propostas de mudança"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'supplier_messages',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column(
            'purchase_order_id',
            sa.Integer(),
            sa.ForeignKey('purchase_orders.id'),
            nullable=False,
            index=True,
        ),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('context', JSONB(), nullable=False),
        sa.Column('proposal', JSONB()),
        sa.Column('notes', JSONB(), nullable=False),
        sa.Column('reader', sa.String(80), nullable=False),
        sa.Column('input_tokens', sa.Integer(), nullable=False),
        sa.Column('output_tokens', sa.Integer(), nullable=False),
        sa.Column('cost_usd', sa.Numeric(12, 6), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('supplier_messages')
