import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamp, utcnow
from app.money import MoneyColumn


class Refund(Base):
    """Dinheiro a devolver. Um pedido pode ter vários, um por devolução parcial."""

    __tablename__ = "refunds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), nullable=False, index=True)
    # Enviada ao gateway: repetir o pedido de estorno não devolve o dinheiro de novo.
    key: Mapped[str] = mapped_column(
        String(36), nullable=False, unique=True, default=lambda: str(uuid.uuid4())
    )
    amount: Mapped[Decimal] = mapped_column(MoneyColumn, nullable=False)
    created_at: Mapped[datetime] = mapped_column(Timestamp, nullable=False, default=utcnow)
    done_at: Mapped[datetime | None] = mapped_column(Timestamp, nullable=True)
