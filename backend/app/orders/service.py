from fastapi import HTTPException
from sqlalchemy.orm import Session, selectinload

from app.notifications.service import notify_status_change
from app.orders.models import Order


def list_orders(db: Session) -> list[Order]:
    return (
        db.query(Order)
        .options(selectinload(Order.items))
        .order_by(Order.created_at.desc())
        .all()
    )


def get_order(db: Session, order_id: int) -> Order:
    order = (
        db.query(Order)
        .options(selectinload(Order.items))
        .filter(Order.id == order_id)
        .first()
    )
    if not order:
        raise HTTPException(status_code=404, detail="Pedido nao encontrado")
    return order


def update_status(db: Session, order_id: int, status: str) -> Order:
    order = get_order(db, order_id)
    old_status = order.status
    order.status = status
    if status == "Pago":
        order.payment_status = "aprovado"
    if status == "Cancelado":
        order.payment_status = "cancelado"
    db.commit()

    notify_status_change(db, order, old_status)
    return get_order(db, order_id)
