from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, Timestamp, utcnow
from app.money import MoneyColumn


class PurchaseStatus(StrEnum):
    OPEN = "Aberta"
    RECEIVED = "Recebida"
    CLOSED = "Encerrada"  # o fornecedor não vai entregar o que falta


class Supplier(Base):
    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)


class SupplyTerm(Base):
    """De quem se compra um produto, e em que condições. Um fornecedor por produto."""

    __tablename__ = "supply_terms"
    __table_args__ = (
        CheckConstraint("lead_days > 0 AND lot > 0 AND unit_cost > 0", name="ck_supply_terms"),
    )

    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), primary_key=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"), nullable=False)
    lead_days: Mapped[int] = mapped_column(Integer, nullable=False)
    lot: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(MoneyColumn, nullable=False)


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("suppliers.id"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=PurchaseStatus.OPEN
    )
    created_at: Mapped[datetime] = mapped_column(Timestamp, nullable=False, default=utcnow)

    lines: Mapped[list["PurchaseLine"]] = relationship(
        order_by="(PurchaseLine.expected_on, PurchaseLine.id)", cascade="all, delete-orphan"
    )
    events: Mapped[list["PurchaseEvent"]] = relationship(order_by="PurchaseEvent.id")


class PurchaseLine(Base):
    """Uma entrega prevista. Entrega dividida em duas datas são duas linhas."""

    __tablename__ = "purchase_lines"
    __table_args__ = (
        CheckConstraint("received BETWEEN 0 AND quantity", name="ck_purchase_lines_received"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    purchase_order_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_orders.id"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    received: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unit_cost: Mapped[Decimal] = mapped_column(MoneyColumn, nullable=False)
    expected_on: Mapped[date] = mapped_column(Date, nullable=False)


class PurchaseReceipt(Base):
    __tablename__ = "purchase_receipts"
    __table_args__ = (
        UniqueConstraint("purchase_order_id", "document", name="uq_purchase_receipts_document"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    purchase_order_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_orders.id"), nullable=False
    )
    document: Mapped[str] = mapped_column(String(60), nullable=False)
    created_at: Mapped[datetime] = mapped_column(Timestamp, nullable=False, default=utcnow)


class PurchaseEvent(Base):
    """Histórico do que foi combinado e recebido."""

    __tablename__ = "purchase_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    purchase_order_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_orders.id"), nullable=False, index=True
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(Timestamp, nullable=False, default=utcnow)
