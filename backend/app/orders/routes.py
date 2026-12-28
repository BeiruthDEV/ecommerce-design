from typing import Annotated

from fastapi import APIRouter, Depends, Header, Response
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.database import RecordId, get_db
from app.orders import checkout as checkout_service
from app.orders import service
from app.orders.schemas import CheckoutRequest, OrderResponse, OrderStatusUpdate

router = APIRouter()
ADMIN = {"tags": ["orders"], "dependencies": [Depends(require_admin)]}


@router.post("/checkout", response_model=OrderResponse, status_code=201, tags=["checkout"])
def checkout(
    payload: CheckoutRequest,
    response: Response,
    idempotency_key: Annotated[
        str | None,
        Header(
            min_length=8,
            max_length=100,
            description="Valor unico por compra. Repetir devolve o mesmo pedido (200).",
        ),
    ] = None,
    db: Session = Depends(get_db),
):
    order, created = checkout_service.checkout(db, payload, idempotency_key)
    if not created:
        response.status_code = 200
    return order


@router.get("/orders", response_model=list[OrderResponse], **ADMIN)
def list_orders(db: Session = Depends(get_db)):
    return service.list_orders(db)


@router.get("/orders/{order_id}", response_model=OrderResponse, **ADMIN)
def get_order(order_id: RecordId, db: Session = Depends(get_db)):
    return service.get_order(db, order_id)


@router.patch("/orders/{order_id}/status", response_model=OrderResponse, **ADMIN)
def update_order_status(
    order_id: RecordId,
    payload: OrderStatusUpdate,
    db: Session = Depends(get_db),
):
    return service.update_status(db, order_id, payload.status)
