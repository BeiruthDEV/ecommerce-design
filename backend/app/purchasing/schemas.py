from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.database import RecordId, text_field
from app.money import Money

Quantity = Annotated[int, Field(gt=0, le=1_000_000)]


class SupplierRequest(BaseModel):
    name: Annotated[str, text_field(2, 120)]


class SupplierResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class SupplyTermData(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    supplier_id: RecordId
    lead_days: int = Field(gt=0, le=180)
    lot: int = Field(gt=0, le=100_000)
    unit_cost: Annotated[Money, Field(gt=0, max_digits=12, decimal_places=2)]


class LineRequest(BaseModel):
    product_id: RecordId
    quantity: Quantity
    unit_cost: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
    expected_on: date


class PurchaseOrderRequest(BaseModel):
    supplier_id: RecordId
    lines: Annotated[list[LineRequest], Field(min_length=1)]


class ReceivedItem(BaseModel):
    product_id: RecordId
    quantity: Quantity


class ReceiptRequest(BaseModel):
    document: Annotated[str, text_field(1, 60)] = Field(description="Numero da nota fiscal")
    items: Annotated[list[ReceivedItem], Field(min_length=1)]


class Delivery(BaseModel):
    expected_on: date
    quantity: Quantity


class ScheduleRequest(BaseModel):
    """Novo combinado para o que ainda falta entregar de um produto."""

    product_id: RecordId
    deliveries: list[Delivery]
    cancel_remaining: bool = Field(
        default=False, description="O que nao estiver em deliveries nao vira mais"
    )
    reason: Annotated[str, text_field(3, 500)]


class LineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_id: int
    quantity: int
    received: int
    unit_cost: Money
    expected_on: date


class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    description: str
    created_at: datetime


class PurchaseOrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    supplier_id: int
    status: str
    created_at: datetime
    lines: list[LineResponse]
    events: list[EventResponse]
