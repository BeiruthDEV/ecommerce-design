from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, Timestamp, utcnow


class MessageStatus(StrEnum):
    # Também é o estado inicial: se a leitura cair no meio, a mensagem já está com alguém.
    NEEDS_PERSON = "Precisa de pessoa"
    AWAITING_APPROVAL = "Aguarda aprovacao"
    NO_CHANGE = "Sem mudanca"
    APPLIED = "Aplicada"
    DISMISSED = "Dispensada"


class SupplierMessage(Base):
    __tablename__ = "supplier_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    purchase_order_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_orders.id"), nullable=False, index=True
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=MessageStatus.NEEDS_PERSON
    )
    # O que faltava entregar quando a mensagem foi lida. Se mudar, a proposta não vale mais.
    context: Mapped[list] = mapped_column(JSONB, nullable=False)
    proposal: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    notes: Mapped[list] = mapped_column(JSONB, nullable=False)
    reader: Mapped[str] = mapped_column(String(80), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cost_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(Timestamp, nullable=False, default=utcnow)
