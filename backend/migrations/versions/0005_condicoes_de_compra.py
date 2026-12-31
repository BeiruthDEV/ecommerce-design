"""condições de compra por produto"""

from alembic import op
import sqlalchemy as sa

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'supply_terms',
        sa.Column('product_id', sa.Integer(), sa.ForeignKey('products.id'), primary_key=True),
        sa.Column('supplier_id', sa.Integer(), sa.ForeignKey('suppliers.id'), nullable=False),
        sa.Column('lead_days', sa.Integer(), nullable=False),
        sa.Column('lot', sa.Integer(), nullable=False),
        sa.Column('unit_cost', sa.Numeric(12, 2), nullable=False),
        sa.CheckConstraint(
            'lead_days > 0 AND lot > 0 AND unit_cost > 0', name='ck_supply_terms'
        ),
    )


def downgrade() -> None:
    op.drop_table('supply_terms')
