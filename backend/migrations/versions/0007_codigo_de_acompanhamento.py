"""código com que o cliente acompanha o próprio pedido"""

from alembic import op
import sqlalchemy as sa

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('orders', sa.Column('tracking_code', sa.String(length=36), nullable=True))
    op.execute("UPDATE orders SET tracking_code = gen_random_uuid()::text")
    op.alter_column('orders', 'tracking_code', nullable=False)
    op.create_unique_constraint('orders_tracking_code_key', 'orders', ['tracking_code'])


def downgrade() -> None:
    op.drop_column('orders', 'tracking_code')
