import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamp, utcnow
from app.money import MoneyColumn


class OrderStatus(StrEnum):
    PENDING = "Pendente"
    PAID = "Pago"
    SHIPPED = "Enviado"
    DELIVERED = "Entregue"
    CANCELLED = "Cancelado"


class PaymentStatus(StrEnum):
    PENDING = "pendente"
    APPROVED = "aprovado"
    REFUSED = "recusado"
    CANCELLED = "cancelado"
    REFUND_PENDING = "estorno_pendente"
    REFUNDED = "estornado"


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        # O worker procura reservas vencidas a cada segundo; a maioria dos pedidos não conta.
        Index(
            "ix_orders_reserved_until",
            "reserved_until",
            postgresql_where=text("status = 'Pendente'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    customer_email: Mapped[str] = mapped_column(String(180), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(40), nullable=False)
    payment_status: Mapped[str] = mapped_column(String(40), nullable=False, default=PaymentStatus.PENDING)
    payment_details: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(40), nullable=False, default=OrderStatus.PENDING)
    # Identifica a cobrança no gateway. Gravada antes da primeira chamada, para que uma
    # nova tentativa, mesmo depois de uma queda, use a mesma chave.
    payment_key: Mapped[str] = mapped_column(
        String(36), nullable=False, unique=True, default=lambda: str(uuid.uuid4())
    )
    reserved_until: Mapped[datetime] = mapped_column(Timestamp, nullable=False)
    # Chave enviada pelo cliente: repetir a mesma compra devolve o mesmo pedido.
    idempotency_key: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=True)
    request_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    subtotal: Mapped[Decimal] = mapped_column(MoneyColumn, nullable=False)
    shipping: Mapped[Decimal] = mapped_column(MoneyColumn, nullable=False)
    discount: Mapped[Decimal] = mapped_column(MoneyColumn, nullable=False)
    total: Mapped[Decimal] = mapped_column(MoneyColumn, nullable=False)
    created_at: Mapped[datetime] = mapped_column(Timestamp, nullable=False, default=utcnow)

    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    product_name: Mapped[str] = mapped_column(String(120), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(MoneyColumn, nullable=False)

    order: Mapped[Order] = relationship(back_populates="items")
