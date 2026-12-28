from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import RecordId, get_db
from app.orders import checkout as checkout_service
from app.orders import service
from app.orders.schemas import CheckoutRequest, OrderResponse, OrderStatusUpdate

router = APIRouter()


@router.post("/checkout", response_model=OrderResponse, status_code=201, tags=["checkout"])
def checkout(payload: CheckoutRequest, db: Session = Depends(get_db)):
    return checkout_service.checkout(db, payload)


@router.get("/orders", response_model=list[OrderResponse], tags=["orders"])
def list_orders(db: Session = Depends(get_db)):
    return service.list_orders(db)


@router.get("/orders/{order_id}", response_model=OrderResponse, tags=["orders"])
def get_order(order_id: RecordId, db: Session = Depends(get_db)):
    return service.get_order(db, order_id)


@router.patch("/orders/{order_id}/status", response_model=OrderResponse, tags=["orders"])
def update_order_status(
    order_id: RecordId,
    payload: OrderStatusUpdate,
    db: Session = Depends(get_db),
):
    return service.update_status(db, order_id, payload.status)
