from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.money import Money


class CheckoutItem(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)


class CheckoutRequest(BaseModel):
    customer_name: str = Field(min_length=2, max_length=120)
    customer_email: EmailStr
    address: str = Field(min_length=5, max_length=255)
    payment_method: str
    items: list[CheckoutItem]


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
    items: list[OrderItemResponse]


class OrderStatusUpdate(BaseModel):
    status: str = Field(pattern="^(Pendente|Pago|Enviado|Entregue|Cancelado)$")
