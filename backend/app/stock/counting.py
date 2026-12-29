"""Contagem física: acerta o sistema com o que existe de verdade."""

from dataclasses import dataclass

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.orders.models import Order, OrderItem, OrderStatus
from app.orders.service import transition
from app.products.models import Product
from app.stock.models import MovementKind
from app.stock.service import record_movement

# Vendido, mas ainda dentro do prédio: quem conta também encontra essas unidades.
IN_BUILDING = (OrderStatus.PENDING, OrderStatus.PAID, OrderStatus.PICKING)
MAX_ATTEMPTS = 3


@dataclass
class CountResult:
    expected: int
    counted: int
    difference: int
    cancelled_orders: list[int]


def count_stock(db: Session, product_id: int, counted: int, reason: str) -> CountResult:
    for _ in range(MAX_ATTEMPTS):
        result = _try_count(db, product_id, counted, reason)
        if result:
            db.commit()
            return result
        # Uma venda simultânea levou as unidades que cobririam a falta: recomeça.
        db.rollback()
    raise HTTPException(
        status_code=409, detail="Falta maior que o que pode ser cancelado agora. Conte de novo."
    )


def _try_count(db: Session, product_id: int, counted: int, reason: str) -> CountResult | None:
    # Um só comando, para as duas parcelas virem do mesmo instante.
    committed = (
        select(func.coalesce(func.sum(OrderItem.quantity), 0))
        .join(Order)
        .where(
            OrderItem.product_id == product_id,
            or_(Order.status.in_(IN_BUILDING), Order.restock_pending),
        )
        .scalar_subquery()
    )
    row = db.execute(
        select(Product.stock, committed.label("committed")).where(Product.id == product_id)
    ).one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Produto nao encontrado")

    expected = row.stock + row.committed
    difference = counted - expected
    cancelled: list[int] = []
    if difference < 0:
        cancelled = _cancel_unfulfillable(db, product_id, -difference - row.stock)
    if difference and not record_movement(
        # A diferença, e não o valor contado: vendas feitas neste meio-tempo continuam valendo.
        db,
        product_id,
        difference,
        MovementKind.ADJUSTMENT,
        note=reason,
    ):
        return None
    return CountResult(expected, counted, difference, cancelled)


def _cancel_unfulfillable(db: Session, product_id: int, missing: int) -> list[int]:
    """Cancela pedidos até liberar `missing` unidades que foram vendidas e não existem."""
    if missing <= 0:
        return []
    # Primeiro quem não pagou, depois as compras mais recentes. Quem está em separação
    # fica de fora: o produto já foi achado. SKIP LOCKED: não espera por outro pedido.
    candidates = db.scalars(
        select(Order)
        .join(OrderItem)
        .where(
            OrderItem.product_id == product_id,
            Order.status.in_((OrderStatus.PENDING, OrderStatus.PAID)),
        )
        .order_by(Order.status == OrderStatus.PAID, Order.id.desc())
        .with_for_update(of=Order, skip_locked=True)
    )
    chosen = []
    for order in candidates:
        if missing <= 0:
            break
        chosen.append(order)
        missing -= sum(i.quantity for i in order.items if i.product_id == product_id)

    # Vários pedidos na mesma transação: trava todos os produtos de uma vez, por id, para
    # manter a ordem das travas do sistema.
    product_ids = {item.product_id for order in chosen for item in order.items}
    db.execute(
        select(Product.id).where(Product.id.in_(product_ids)).order_by(Product.id).with_for_update()
    )
    for order in chosen:
        transition(db, order, OrderStatus.CANCELLED)
    db.flush()
    return sorted(order.id for order in chosen)
