from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.database import MAX_INTEGER, RecordId, text_field
from app.money import Money
from app.orders.models import OrderStatus


class CheckoutItem(BaseModel):
    product_id: RecordId
    quantity: int = Field(gt=0)


class CheckoutRequest(BaseModel):
    customer_name: Annotated[str, text_field(2, 120)]
    customer_email: Annotated[EmailStr, Field(max_length=180)]
    address: Annotated[str, text_field(5, 255)]
    payment_method: Annotated[str, text_field(1, 40)]
    items: list[CheckoutItem]
    # Total que o cliente viu. Se o preço mudou desde então, a compra é recusada com
    # 409 em vez de cobrar outro valor.
    expected_total: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)] | None = None


class OrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name: str
    quantity: int
    unit_price: Money


class RefundResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    amount: Money
    created_at: datetime
    done_at: datetime | None


class TrackingResponse(BaseModel):
    """O que o código de acompanhamento mostra: nada que identifique o comprador."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    payment_method: str
    payment_status: str
    payment_details: str
    status: str
    subtotal: Money
    shipping: Money
    discount: Money
    total: Money
    created_at: datetime
    reserved_until: datetime
    delivered_at: datetime | None
    items: list[OrderItemResponse]
    refunds: list[RefundResponse]


class OrderResponse(TrackingResponse):
    customer_name: str
    customer_email: str
    address: str
    restock_pending: bool


class CheckoutResponse(OrderResponse):
    tracking_code: str = Field(description="Guarde: da acesso ao pedido em GET /tracking")


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class StockItem(BaseModel):
    product_id: RecordId
    quantity: int = Field(gt=0, le=MAX_INTEGER)


class RestockRequest(BaseModel):
    damaged: list[StockItem] = Field(default=[], description="O que voltou sem condicao de venda")


class ReturnedItem(BaseModel):
    product_id: RecordId
    quantity: int = Field(gt=0, le=MAX_INTEGER)
    damaged: int = Field(default=0, ge=0, description="Destas, quantas nao podem ser revendidas")

    @model_validator(mode="after")
    def damaged_within_quantity(self) -> Self:
        if self.damaged > self.quantity:
            raise ValueError("damaged nao pode passar de quantity")
        return self


class ReturnRequest(BaseModel):
    protocol: Annotated[str, text_field(1, 60)] = Field(
        description="Identifica a devolucao. Repetir nao devolve o dinheiro de novo."
    )
    reason: Literal["arrependimento", "defeito"]
    items: Annotated[list[ReturnedItem], Field(min_length=1)]


class ReturnedItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_id: int
    quantity: int
    damaged: int


class ReturnResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    protocol: str
    reason: str
    refund_amount: Money
    created_at: datetime
    items: list[ReturnedItemResponse]
