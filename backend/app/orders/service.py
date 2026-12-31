from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import utcnow
from app.orders.models import Order, OrderStatus, PaymentStatus
from app.outbox.models import TaskKind
from app.outbox.service import enqueue
from app.payments.models import Refund
from app.stock.models import MovementKind
from app.stock.service import record_movement

TRANSITIONS: dict[str, set[str]] = {
    OrderStatus.PENDING: {OrderStatus.PAID, OrderStatus.CANCELLED},
    OrderStatus.PAID: {OrderStatus.PICKING, OrderStatus.SHIPPED, OrderStatus.CANCELLED},
    OrderStatus.PICKING: {OrderStatus.SHIPPED, OrderStatus.CANCELLED},
    OrderStatus.SHIPPED: {OrderStatus.DELIVERED},
    OrderStatus.DELIVERED: {OrderStatus.RETURNED},
    OrderStatus.CANCELLED: set(),
    OrderStatus.RETURNED: set(),
}


def list_orders(db: Session) -> list[Order]:
    return (
        db.query(Order)
        .options(selectinload(Order.items), selectinload(Order.refunds))
        .order_by(Order.created_at.desc())
        .all()
    )


def get_order(db: Session, order_id: int) -> Order:
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Pedido nao encontrado")
    return order


def get_order_by_code(db: Session, tracking_code: UUID) -> Order:
    order = db.scalar(select(Order).where(Order.tracking_code == str(tracking_code)))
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
    if status == OrderStatus.PAID:
        raise HTTPException(
            status_code=409, detail="O pagamento so pode ser confirmado pelo gateway"
        )
    if status == OrderStatus.RETURNED:
        raise HTTPException(
            status_code=409, detail="Registre a devolucao em /orders/{id}/returns"
        )
    transition(db, order, status)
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
        if old_status == OrderStatus.PICKING:
            # Os produtos estão numa caixa, não na prateleira. O dinheiro volta já; o
            # saldo, só em `restock`.
            order.restock_pending = True
        else:
            for item in sorted(order.items, key=lambda item: item.product_id):
                record_movement(
                    db, item.product_id, item.quantity, MovementKind.RETURN, order.id
                )
        if order.payment_status == PaymentStatus.APPROVED:
            request_refund(db, order, order.total)
        elif order.payment_status == PaymentStatus.PENDING:
            enqueue(db, TaskKind.CLOSE, order.id)
    elif status == OrderStatus.DELIVERED:
        order.delivered_at = utcnow()
    enqueue(db, TaskKind.NOTIFY, order.id, message=f"{old_status} para {status}")


def request_refund(db: Session, order: Order, amount: Decimal) -> None:
    """Único caminho para devolver dinheiro. Exige o pedido travado por quem chama."""
    if not amount:
        return
    refunded = sum((refund.amount for refund in order.refunds), Decimal(0)) + amount
    if refunded > order.total:
        raise RuntimeError(f"pedido {order.id}: estorno de {refunded} acima de {order.total}")
    order.refunds.append(Refund(order_id=order.id, amount=amount))
    if refunded == order.total:
        order.payment_status = PaymentStatus.REFUND_PENDING
    enqueue(db, TaskKind.REFUND, order.id)
