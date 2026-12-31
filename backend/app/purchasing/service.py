from collections import Counter
from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.products.models import Product
from app.purchasing.models import (
    PurchaseEvent,
    PurchaseLine,
    PurchaseOrder,
    PurchaseReceipt,
    PurchaseStatus,
    Supplier,
)
from app.purchasing.schemas import PurchaseOrderRequest, ReceiptRequest, ScheduleRequest
from app.stock.models import MovementKind, StockMovement
from app.stock.service import record_movement

# "Vence hoje" depende de onde o depósito está, não do relógio UTC do servidor.
WAREHOUSE_TIMEZONE = ZoneInfo("America/Sao_Paulo")


def today() -> date:
    return datetime.now(WAREHOUSE_TIMEZONE).date()


def _require_future(dates: list[date]) -> None:
    if any(day < today() for day in dates):
        raise HTTPException(status_code=422, detail="Previsao de entrega no passado")


def create_purchase_order(db: Session, payload: PurchaseOrderRequest) -> PurchaseOrder:
    _require_future([line.expected_on for line in payload.lines])
    if not db.get(Supplier, payload.supplier_id):
        raise HTTPException(status_code=404, detail="Fornecedor nao encontrado")
    product_ids = {line.product_id for line in payload.lines}
    found = db.scalars(select(Product.id).where(Product.id.in_(product_ids))).all()
    if len(found) != len(product_ids):
        raise HTTPException(status_code=404, detail="Produto nao encontrado")
    order = PurchaseOrder(
        supplier_id=payload.supplier_id,
        lines=[PurchaseLine(**line.model_dump(), received=0) for line in payload.lines],
        events=[PurchaseEvent(description="Pedido criado.")],
    )
    db.add(order)
    db.commit()
    return order


def list_purchase_orders(db: Session, late: bool) -> list[PurchaseOrder]:
    query = select(PurchaseOrder).order_by(PurchaseOrder.id.desc())
    if late:
        query = query.where(
            PurchaseOrder.status == PurchaseStatus.OPEN,
            PurchaseOrder.lines.any(
                (PurchaseLine.received < PurchaseLine.quantity)
                & (PurchaseLine.expected_on < today())
            ),
        )
    return list(db.scalars(query))


def lock_purchase_order(db: Session, purchase_order_id: int) -> PurchaseOrder:
    order = db.scalar(
        select(PurchaseOrder)
        .where(PurchaseOrder.id == purchase_order_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if not order:
        raise HTTPException(status_code=404, detail="Pedido de compra nao encontrado")
    return order


def receive(
    db: Session, purchase_order_id: int, payload: ReceiptRequest
) -> tuple[PurchaseOrder, bool]:
    """Dá entrada em uma nota fiscal. Repetir a mesma nota não tem efeito."""
    order = lock_purchase_order(db, purchase_order_id)
    quantities = Counter()
    for item in payload.items:
        quantities[item.product_id] += item.quantity

    previous = db.scalar(
        select(PurchaseReceipt).where(
            PurchaseReceipt.purchase_order_id == order.id,
            PurchaseReceipt.document == payload.document,
        )
    )
    if previous:
        recorded = dict(
            db.execute(
                select(StockMovement.product_id, StockMovement.quantity).where(
                    StockMovement.receipt_id == previous.id
                )
            ).all()
        )
        if recorded != dict(quantities):
            raise HTTPException(
                status_code=409, detail="Nota ja recebida com quantidades diferentes"
            )
        return order, False
    _require_open(order)

    receipt = PurchaseReceipt(purchase_order_id=order.id, document=payload.document)
    db.add(receipt)
    db.flush()
    for product_id, quantity in sorted(quantities.items()):
        _allocate(order, product_id, quantity)
        record_movement(
            db, product_id, quantity, MovementKind.PURCHASE, receipt_id=receipt.id
        )
    if all(line.received == line.quantity for line in order.lines):
        order.status = PurchaseStatus.RECEIVED
    summary = ", ".join(f"{q} do produto {p}" for p, q in sorted(quantities.items()))
    order.events.append(PurchaseEvent(description=f"Nota {payload.document}: {summary}."))
    db.commit()
    return order, True


def _allocate(order: PurchaseOrder, product_id: int, quantity: int) -> None:
    """Abate da entrega prevista mais antiga para a mais nova."""
    for line in order.lines:
        if line.product_id == product_id:
            taken = min(quantity, line.quantity - line.received)
            line.received += taken
            quantity -= taken
    if quantity:
        raise HTTPException(
            status_code=409,
            detail=f"Produto {product_id}: {quantity} unidade(s) acima do pedido",
        )


def reschedule(db: Session, purchase_order_id: int, payload: ScheduleRequest) -> PurchaseOrder:
    order = lock_purchase_order(db, purchase_order_id)
    apply_schedule(order, payload)
    db.commit()
    return order


def apply_schedule(order: PurchaseOrder, payload: ScheduleRequest) -> None:
    """Atraso, entrega dividida ou desistência: troca a previsão do que falta.

    Quem chama já travou o pedido e faz o commit.
    """
    _require_future([delivery.expected_on for delivery in payload.deliveries])
    _require_open(order)
    open_lines = [
        line
        for line in order.lines
        if line.product_id == payload.product_id and line.received < line.quantity
    ]
    remaining = sum(line.quantity - line.received for line in open_lines)
    promised = sum(delivery.quantity for delivery in payload.deliveries)
    if not remaining:
        raise HTTPException(status_code=409, detail="Nada a receber deste produto")
    if promised > remaining:
        raise HTTPException(
            status_code=409, detail=f"Faltam {remaining}, mas foram combinadas {promised}"
        )
    if promised < remaining and not payload.cancel_remaining:
        # Não adivinha o destino da diferença: quem combinou precisa dizer.
        raise HTTPException(
            status_code=409,
            detail=f"{remaining - promised} unidade(s) sem data. Informe ou cancele o restante",
        )

    unit_cost = open_lines[0].unit_cost
    for line in open_lines:
        if line.received:
            line.quantity = line.received
        else:
            order.lines.remove(line)
    for delivery in payload.deliveries:
        order.lines.append(
            PurchaseLine(
                product_id=payload.product_id,
                quantity=delivery.quantity,
                received=0,
                unit_cost=unit_cost,
                expected_on=delivery.expected_on,
            )
        )
    if all(line.received == line.quantity for line in order.lines):
        order.status = PurchaseStatus.CLOSED
    plan = ", ".join(f"{d.quantity} em {d.expected_on:%d/%m/%Y}" for d in payload.deliveries)
    if promised < remaining:
        plan = f"{plan or 'nenhuma entrega'}; {remaining - promised} cancelada(s)"
    order.events.append(
        PurchaseEvent(
            description=f"Produto {payload.product_id}: {plan}. Motivo: {payload.reason}"
        )
    )


def _require_open(order: PurchaseOrder) -> None:
    if order.status != PurchaseStatus.OPEN:
        raise HTTPException(status_code=409, detail=f"Pedido de compra {order.status}")
