from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, Index, Integer, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamp, utcnow


class MovementKind(StrEnum):
    INITIAL = "inicial"
    SALE = "venda"
    RETURN = "devolucao"  # pedido cancelado: o produto não chegou a sair
    CUSTOMER_RETURN = "devolucao_cliente"
    PURCHASE = "compra"
    LOSS = "perda"
    ADJUSTMENT = "ajuste"  # contagem física


class StockMovement(Base):
    """Livro de estoque: só recebe linhas novas. A soma por produto é o saldo."""

    __tablename__ = "stock_movements"
    __table_args__ = (
        # Um pedido baixa e devolve cada produto no máximo uma vez. Devoluções do cliente
        # ficam de fora: podem ser várias, e quem impede a repetição é o protocolo.
        Index(
            "uq_stock_movements_order",
            "order_id",
            "product_id",
            "kind",
            unique=True,
            postgresql_where=text("kind IN ('venda', 'devolucao')"),
        ),
        UniqueConstraint("receipt_id", "product_id", name="uq_stock_movements_receipt"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"), nullable=False, index=True
    )
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"), nullable=True)
    receipt_id: Mapped[int | None] = mapped_column(
        ForeignKey("purchase_receipts.id"), nullable=True
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(Timestamp, nullable=False, default=utcnow)
