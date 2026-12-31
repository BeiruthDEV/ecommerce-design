from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Response
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.database import RecordId, get_db
from app.orders import checkout as checkout_service
from app.orders import returns, service
from app.orders.schemas import (
    CheckoutRequest,
    CheckoutResponse,
    OrderResponse,
    OrderStatusUpdate,
    RestockRequest,
    ReturnRequest,
    ReturnResponse,
    TrackingResponse,
)

router = APIRouter()
ADMIN = {"tags": ["orders"], "dependencies": [Depends(require_admin)]}


@router.post("/checkout", response_model=CheckoutResponse, status_code=201, tags=["checkout"])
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


@router.get("/tracking", response_model=TrackingResponse, tags=["checkout"])
def track_order(
    # No cabeçalho, e não no endereço, que ficaria nos logs e no histórico do navegador.
    tracking_code: Annotated[UUID, Header(description="Codigo devolvido pelo checkout")],
    response: Response,
    db: Session = Depends(get_db),
):
    # O endereço é igual para todos: um cache entregaria o pedido de outra pessoa.
    response.headers["Cache-Control"] = "no-store"
    return service.get_order_by_code(db, tracking_code)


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


@router.post("/orders/{order_id}/restock", response_model=OrderResponse, **ADMIN)
def restock(order_id: RecordId, payload: RestockRequest, db: Session = Depends(get_db)):
    return returns.restock(db, order_id, payload.damaged)


@router.post(
    "/orders/{order_id}/returns", response_model=ReturnResponse, status_code=201, **ADMIN
)
def return_items(
    order_id: RecordId,
    payload: ReturnRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    order_return, created = returns.return_items(db, order_id, payload)
    if not created:
        response.status_code = 200
    return order_return
