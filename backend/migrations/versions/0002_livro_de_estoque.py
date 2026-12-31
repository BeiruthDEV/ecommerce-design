"""livro de movimentações de estoque"""

from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Se houver saldo negativo (a falha 2 permitia), a migração para aqui de propósito:
    # o valor certo depende de contagem física, não de um palpite do código.
    op.create_check_constraint('ck_products_stock', 'products', 'stock >= 0')
    op.create_table(
        'stock_movements',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('product_id', sa.Integer(), nullable=False),
        sa.Column('order_id', sa.Integer(), nullable=True),
        sa.Column('kind', sa.String(length=20), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['order_id'], ['orders.id']),
        sa.ForeignKeyConstraint(['product_id'], ['products.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('order_id', 'product_id', 'kind', name='uq_stock_movements_order'),
    )
    op.create_index('ix_stock_movements_product_id', 'stock_movements', ['product_id'])
    # O histórico anterior não foi registrado: o livro começa do saldo atual.
    op.execute(
        "INSERT INTO stock_movements (product_id, kind, quantity, created_at) "
        "SELECT id, 'inicial', stock, now() AT TIME ZONE 'UTC' FROM products WHERE stock > 0"
    )


def downgrade() -> None:
    op.drop_table('stock_movements')
    op.drop_constraint('ck_products_stock', 'products', type_='check')
