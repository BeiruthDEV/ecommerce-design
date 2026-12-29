"""O que volta fisicamente: separação cancelada e devolução do cliente."""

from collections import Counter
from datetime import timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import utcnow
from app.money import round_money
from app.orders.models import (
    Order,
    OrderReturn,
    OrderReturnItem,
    OrderStatus,
    PaymentStatus,
)
from app.orders.schemas import ReturnRequest, StockItem
from app.orders.service import lock_order, request_refund, transition
from app.stock.models import MovementKind
from app.stock.service import record_movement

# Prazos do Código de Defesa do Consumidor para compra à distância (arts. 49 e 26).
DEADLINES = {"arrependimento": timedelta(days=7), "defeito": timedelta(days=90)}


def restock(db: Session, order_id: int, damaged: list[StockItem]) -> Order:
    """Confirma que o conteúdo da caixa de um pedido cancelado voltou à prateleira."""
    order = lock_order(db, order_id)
    if not order.restock_pending:
        raise HTTPException(status_code=409, detail="Pedido sem itens a recolocar")
    lost = Counter()
    for item in damaged:
        lost[item.product_id] += item.quantity
    bought = {item.product_id: item.quantity for item in order.items}
    _check_limit(lost, bought)
    for product_id, quantity in sorted(bought.items()):
        _put_back(db, order_id, product_id, quantity, lost[product_id], MovementKind.RETURN)
    order.restock_pending = False
    db.commit()
    return order


def return_items(db: Session, order_id: int, payload: ReturnRequest) -> tuple[OrderReturn, bool]:
    """Registra produtos que o cliente devolveu, já recebidos e inspecionados."""
    order = lock_order(db, order_id)
    received, damaged = Counter(), Counter()
    for item in payload.items:
        received[item.product_id] += item.quantity
        damaged[item.product_id] += item.damaged

    previous = db.scalar(
        select(OrderReturn).where(
            OrderReturn.order_id == order_id, OrderReturn.protocol == payload.protocol
        )
    )
    if previous:
        if {i.product_id: (i.quantity, i.damaged) for i in previous.items} != {
            p: (received[p], damaged[p]) for p in received
        }:
            raise HTTPException(status_code=409, detail="Protocolo ja usado com outros itens")
        return previous, False

    if order.status != OrderStatus.DELIVERED:
        raise HTTPException(status_code=409, detail=f"Pedido {order.status} nao aceita devolucao")
    if utcnow() > order.delivered_at + DEADLINES[payload.reason]:
        raise HTTPException(status_code=409, detail="Prazo de devolucao encerrado")

    returned_before = Counter()
    for earlier in db.scalars(select(OrderReturn).where(OrderReturn.order_id == order_id)):
        for item in earlier.items:
            returned_before[item.product_id] += item.quantity
    bought = {item.product_id: item.quantity for item in order.items}
    returned_after = returned_before + received
    _check_limit(returned_after, bought)

    amount = _refund_due(order, returned_after) - _refund_due(order, returned_before)
    order_return = OrderReturn(
        order_id=order_id,
        protocol=payload.protocol,
        reason=payload.reason,
        refund_amount=amount,
        items=[
            OrderReturnItem(product_id=p, quantity=received[p], damaged=damaged[p])
            for p in sorted(received)
        ],
    )
    db.add(order_return)
    for product_id in sorted(received):
        _put_back(
            db,
            order_id,
            product_id,
            received[product_id],
            damaged[product_id],
            MovementKind.CUSTOMER_RETURN,
        )
    request_refund(db, order, amount)
    if returned_after == Counter(bought):
        transition(db, order, OrderStatus.RETURNED)
    db.commit()
    return order_return, True


def _refund_due(order: Order, returned: Counter) -> Decimal:
    """Total a devolver quando `returned` já voltou.

    Cada devolução paga a diferença entre dois totais acumulados: assim os centavos
    arredondados não se somam, e devolver tudo aos poucos dá o mesmo que de uma vez.
    """
    if not order.subtotal:
        return Decimal(0)
    if returned == Counter({item.product_id: item.quantity for item in order.items}):
        return order.total  # inclui o frete
    value = sum(
        (item.unit_price * returned[item.product_id] for item in order.items), Decimal(0)
    )
    return round_money(value * (order.subtotal - order.discount) / order.subtotal)


def _check_limit(requested: Counter, bought: dict[int, int]) -> None:
    for product_id, quantity in requested.items():
        if quantity > bought.get(product_id, 0):
            raise HTTPException(
                status_code=409, detail=f"Quantidade acima da comprada: produto {product_id}"
            )


def _put_back(
    db: Session, order_id: int, product_id: int, quantity: int, damaged: int, kind: MovementKind
) -> None:
    """Tudo entra no livro; o avariado sai em seguida como perda, e não some sem registro."""
    record_movement(db, product_id, quantity, kind, order_id)
    if damaged:
        record_movement(db, product_id, -damaged, MovementKind.LOSS, order_id)
