import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    false,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamp, utcnow
from app.money import MoneyColumn
from app.payments.models import Refund


class OrderStatus(StrEnum):
    PENDING = "Pendente"
    PAID = "Pago"
    PICKING = "Em separacao"
    SHIPPED = "Enviado"
    DELIVERED = "Entregue"
    CANCELLED = "Cancelado"
    RETURNED = "Devolvido"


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
    # Quem tem este código vê o pedido. Fica em texto, e não em hash, porque repetir a
    # compra precisa devolvê-lo, e quem lê o banco já vê o pedido inteiro.
    tracking_code: Mapped[str] = mapped_column(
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
    delivered_at: Mapped[datetime | None] = mapped_column(Timestamp, nullable=True)
    # Cancelado com os produtos já fora da prateleira: só voltam ao saldo quando alguém
    # confirmar que voltaram de verdade.
    restock_pending: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )

    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
    )
    refunds: Mapped[list[Refund]] = relationship(order_by=Refund.id)


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    product_name: Mapped[str] = mapped_column(String(120), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(MoneyColumn, nullable=False)

    order: Mapped[Order] = relationship(back_populates="items")


class OrderReturn(Base):
    """Produtos que o cliente devolveu, já conferidos no depósito."""

    __tablename__ = "order_returns"
    __table_args__ = (
        UniqueConstraint("order_id", "protocol", name="uq_order_returns_protocol"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), nullable=False)
    protocol: Mapped[str] = mapped_column(String(60), nullable=False)
    reason: Mapped[str] = mapped_column(String(20), nullable=False)
    refund_amount: Mapped[Decimal] = mapped_column(MoneyColumn, nullable=False)
    created_at: Mapped[datetime] = mapped_column(Timestamp, nullable=False, default=utcnow)

    items: Mapped[list["OrderReturnItem"]] = relationship(order_by="OrderReturnItem.product_id")


class OrderReturnItem(Base):
    __tablename__ = "order_return_items"
    __table_args__ = (
        CheckConstraint(
            "quantity > 0 AND damaged BETWEEN 0 AND quantity", name="ck_order_return_items"
        ),
    )

    order_return_id: Mapped[int] = mapped_column(
        ForeignKey("order_returns.id"), primary_key=True
    )
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), primary_key=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    damaged: Mapped[int] = mapped_column(Integer, nullable=False)
