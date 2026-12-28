from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.notifications.service import notify_status_change
from app.orders.models import Order, OrderStatus, PaymentStatus
from app.stock.models import MovementKind
from app.stock.service import record_movement

TRANSITIONS: dict[str, set[str]] = {
    OrderStatus.PENDING: {OrderStatus.PAID, OrderStatus.CANCELLED},
    OrderStatus.PAID: {OrderStatus.SHIPPED, OrderStatus.CANCELLED},
    OrderStatus.SHIPPED: {OrderStatus.DELIVERED},
    OrderStatus.DELIVERED: set(),
    OrderStatus.CANCELLED: set(),
}


def list_orders(db: Session) -> list[Order]:
    return (
        db.query(Order)
        .options(selectinload(Order.items))
        .order_by(Order.created_at.desc())
        .all()
    )


def get_order(db: Session, order_id: int) -> Order:
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Pedido nao encontrado")
    return order


def lock_order(db: Session, order_id: int) -> Order:
    """Trava o pedido até o fim da transação e lê o estado mais recente.

    Ordem das travas em todo o sistema: primeiro o pedido, depois os produtos por id.
    """
    order = db.scalar(
        select(Order)
        .where(Order.id == order_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if not order:
        raise HTTPException(status_code=404, detail="Pedido nao encontrado")
    return order


def update_status(db: Session, order_id: int, status: str) -> Order:
    """Mudança pedida pelo administrador."""
    order = lock_order(db, order_id)
    was_paid = order.status == OrderStatus.PAID
    transition(db, order, status)
    if status == OrderStatus.PAID:
        order.payment_status = PaymentStatus.APPROVED
    if status == OrderStatus.CANCELLED:
        order.payment_status = (
            PaymentStatus.REFUND_PENDING if was_paid else PaymentStatus.CANCELLED
        )
    db.commit()
    return order


def transition(db: Session, order: Order, status: str) -> None:
    """Único caminho para mudar `order.status`. Exige o pedido travado por quem chama."""
    if status not in TRANSITIONS[order.status]:
        raise HTTPException(
            status_code=409,
            detail=f"Pedido {order.status} nao pode passar para {status}",
        )
    old_status, order.status = order.status, status
    if status == OrderStatus.CANCELLED:
        for item in sorted(order.items, key=lambda item: item.product_id):
            record_movement(db, item.product_id, item.quantity, MovementKind.RETURN, order.id)
    notify_status_change(db, order, old_status)
