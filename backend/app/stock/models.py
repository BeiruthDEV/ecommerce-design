from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamp, utcnow


class MovementKind(StrEnum):
    INITIAL = "inicial"
    SALE = "venda"
    RETURN = "devolucao"


class StockMovement(Base):
    """Livro de estoque: só recebe linhas novas. A soma por produto é o saldo."""

    __tablename__ = "stock_movements"
    __table_args__ = (
        # Um pedido baixa e devolve cada produto no máximo uma vez.
        UniqueConstraint("order_id", "product_id", "kind", name="uq_stock_movements_order"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"), nullable=False, index=True
    )
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(Timestamp, nullable=False, default=utcnow)
