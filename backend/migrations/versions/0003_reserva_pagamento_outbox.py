"""reserva com expiração, chaves de cobrança e idempotência, outbox"""

from alembic import op
import sqlalchemy as sa

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

TIMESTAMPS = ('orders', 'notifications', 'stock_movements')


def upgrade() -> None:
    # Os horários eram gravados em UTC, mas sem dizer isso.
    for table in TIMESTAMPS:
        op.alter_column(
            table,
            'created_at',
            type_=sa.DateTime(timezone=True),
            postgresql_using="created_at AT TIME ZONE 'UTC'",
        )

    op.add_column('orders', sa.Column('payment_key', sa.String(length=36), nullable=True))
    op.add_column('orders', sa.Column('reserved_until', sa.DateTime(timezone=True), nullable=True))
    op.add_column('orders', sa.Column('idempotency_key', sa.String(length=100), nullable=True))
    op.add_column('orders', sa.Column('request_hash', sa.String(length=64), nullable=True))
    # Pedidos antigos ainda pendentes ganham mais 30 minutos antes de expirar.
    op.execute(
        "UPDATE orders SET payment_key = gen_random_uuid()::text, "
        "reserved_until = now() + interval '30 minutes'"
    )
    op.alter_column('orders', 'payment_key', nullable=False)
    op.alter_column('orders', 'reserved_until', nullable=False)
    op.create_unique_constraint('orders_payment_key_key', 'orders', ['payment_key'])
    op.create_unique_constraint('orders_idempotency_key_key', 'orders', ['idempotency_key'])
    op.create_index(
        'ix_orders_reserved_until',
        'orders',
        ['reserved_until'],
        postgresql_where=sa.text("status = 'Pendente'"),
    )

    op.create_table(
        'outbox',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('kind', sa.String(length=20), nullable=False),
        sa.Column('order_id', sa.Integer(), nullable=False),
        sa.Column('message', sa.Text(), nullable=True),
        sa.Column('attempts', sa.Integer(), nullable=False),
        sa.Column('available_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('done_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_error', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['order_id'], ['orders.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_outbox_order_id', 'outbox', ['order_id'])
    op.create_index(
        'ix_outbox_pending',
        'outbox',
        ['available_at'],
        postgresql_where=sa.text('done_at IS NULL'),
    )


def downgrade() -> None:
    op.drop_table('outbox')
    op.drop_index('ix_orders_reserved_until', table_name='orders')
    for column in ('request_hash', 'idempotency_key', 'reserved_until', 'payment_key'):
        op.drop_column('orders', column)
    for table in TIMESTAMPS:
        op.alter_column(
            table,
            'created_at',
            type_=sa.DateTime(),
            postgresql_using="created_at AT TIME ZONE 'UTC'",
        )
