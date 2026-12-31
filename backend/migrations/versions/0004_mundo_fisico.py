"""separação, devoluções, estornos parciais, contagem física e compras"""

from alembic import op
import sqlalchemy as sa

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def created_at() -> sa.Column:
    return sa.Column('created_at', sa.DateTime(timezone=True), nullable=False)


def upgrade() -> None:
    op.add_column('orders', sa.Column('delivered_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        'orders',
        sa.Column('restock_pending', sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    # A data real da entrega nunca foi gravada. Contar o prazo de devolução a partir de
    # agora é o único palpite que não tira um direito do cliente.
    op.execute("UPDATE orders SET delivered_at = now() WHERE status = 'Entregue'")

    op.create_table(
        'refunds',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('order_id', sa.Integer(), sa.ForeignKey('orders.id'), nullable=False),
        sa.Column('key', sa.String(length=36), nullable=False, unique=True),
        sa.Column('amount', sa.Numeric(12, 2), nullable=False),
        created_at(),
        sa.Column('done_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_refunds_order_id', 'refunds', ['order_id'])
    # Estornos já prometidos eram sempre do valor inteiro.
    op.execute(
        "INSERT INTO refunds (order_id, key, amount, created_at, done_at) "
        "SELECT id, gen_random_uuid()::text, total, now(), "
        "CASE WHEN payment_status = 'estornado' THEN now() END "
        "FROM orders WHERE payment_status IN ('estorno_pendente', 'estornado')"
    )

    op.create_table(
        'order_returns',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('order_id', sa.Integer(), sa.ForeignKey('orders.id'), nullable=False),
        sa.Column('protocol', sa.String(length=60), nullable=False),
        sa.Column('reason', sa.String(length=20), nullable=False),
        sa.Column('refund_amount', sa.Numeric(12, 2), nullable=False),
        created_at(),
        sa.UniqueConstraint('order_id', 'protocol', name='uq_order_returns_protocol'),
    )
    op.create_table(
        'order_return_items',
        sa.Column(
            'order_return_id', sa.Integer(), sa.ForeignKey('order_returns.id'), primary_key=True
        ),
        sa.Column('product_id', sa.Integer(), sa.ForeignKey('products.id'), primary_key=True),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('damaged', sa.Integer(), nullable=False),
        sa.CheckConstraint(
            'quantity > 0 AND damaged BETWEEN 0 AND quantity', name='ck_order_return_items'
        ),
    )

    op.create_table(
        'suppliers',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('name', sa.String(length=120), nullable=False),
    )
    op.create_table(
        'purchase_orders',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('supplier_id', sa.Integer(), sa.ForeignKey('suppliers.id'), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        created_at(),
    )
    op.create_index('ix_purchase_orders_supplier_id', 'purchase_orders', ['supplier_id'])
    op.create_table(
        'purchase_lines',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column(
            'purchase_order_id', sa.Integer(), sa.ForeignKey('purchase_orders.id'), nullable=False
        ),
        sa.Column('product_id', sa.Integer(), sa.ForeignKey('products.id'), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('received', sa.Integer(), nullable=False),
        sa.Column('unit_cost', sa.Numeric(12, 2), nullable=False),
        sa.Column('expected_on', sa.Date(), nullable=False),
        sa.CheckConstraint('received BETWEEN 0 AND quantity', name='ck_purchase_lines_received'),
    )
    op.create_index('ix_purchase_lines_purchase_order_id', 'purchase_lines', ['purchase_order_id'])
    op.create_table(
        'purchase_receipts',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column(
            'purchase_order_id', sa.Integer(), sa.ForeignKey('purchase_orders.id'), nullable=False
        ),
        sa.Column('document', sa.String(length=60), nullable=False),
        created_at(),
        sa.UniqueConstraint('purchase_order_id', 'document', name='uq_purchase_receipts_document'),
    )
    op.create_table(
        'purchase_events',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column(
            'purchase_order_id', sa.Integer(), sa.ForeignKey('purchase_orders.id'), nullable=False
        ),
        sa.Column('description', sa.Text(), nullable=False),
        created_at(),
    )
    op.create_index(
        'ix_purchase_events_purchase_order_id', 'purchase_events', ['purchase_order_id']
    )

    op.add_column('stock_movements', sa.Column('receipt_id', sa.Integer(), nullable=True))
    op.add_column('stock_movements', sa.Column('note', sa.String(length=200), nullable=True))
    op.create_foreign_key(
        'stock_movements_receipt_id_fkey',
        'stock_movements',
        'purchase_receipts',
        ['receipt_id'],
        ['id'],
    )
    op.create_unique_constraint(
        'uq_stock_movements_receipt', 'stock_movements', ['receipt_id', 'product_id']
    )
    op.drop_constraint('uq_stock_movements_order', 'stock_movements', type_='unique')
    op.create_index(
        'uq_stock_movements_order',
        'stock_movements',
        ['order_id', 'product_id', 'kind'],
        unique=True,
        postgresql_where=sa.text("kind IN ('venda', 'devolucao')"),
    )


def downgrade() -> None:
    # Falha, de propósito, se já houver duas devoluções do mesmo produto: a regra antiga
    # não consegue representá-las.
    op.drop_index('uq_stock_movements_order', table_name='stock_movements')
    op.create_unique_constraint(
        'uq_stock_movements_order', 'stock_movements', ['order_id', 'product_id', 'kind']
    )
    op.drop_column('stock_movements', 'note')
    op.drop_column('stock_movements', 'receipt_id')
    for table in (
        'purchase_events',
        'purchase_receipts',
        'purchase_lines',
        'purchase_orders',
        'suppliers',
        'order_return_items',
        'order_returns',
        'refunds',
    ):
        op.drop_table(table)
    op.drop_column('orders', 'restock_pending')
    op.drop_column('orders', 'delivered_at')
