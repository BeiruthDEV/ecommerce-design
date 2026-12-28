from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.database import RecordId
from app.money import Money
from app.orders.models import OrderStatus


def _text(min_length: int, max_length: int):
    # Remove os espaços das pontas antes de medir: "   " não vale como nome.
    # O PostgreSQL não guarda NUL em texto, por isso o pattern o recusa.
    return StringConstraints(
        strip_whitespace=True,
        min_length=min_length,
        max_length=max_length,
        pattern=r"^[^\x00]*$",
    )


class CheckoutItem(BaseModel):
    product_id: RecordId
    quantity: int = Field(gt=0)


class CheckoutRequest(BaseModel):
    customer_name: Annotated[str, _text(2, 120)]
    customer_email: Annotated[EmailStr, Field(max_length=180)]
    address: Annotated[str, _text(5, 255)]
    payment_method: Annotated[str, _text(1, 40)]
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


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_name: str
    customer_email: str
    address: str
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
    items: list[OrderItemResponse]


class OrderStatusUpdate(BaseModel):
    status: OrderStatus
