from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from enum import StrEnum

import numpy as np
from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.orders.models import Order, OrderItem, OrderStatus
from app.products.models import Product
from app.purchasing.models import PurchaseLine, PurchaseOrder, PurchaseStatus, SupplyTerm
from app.purchasing.service import WAREHOUSE_TIMEZONE, today
from app.replenishment.forecast import HISTORY_DAYS
from app.replenishment.policies import Situation, expected_gain, reorder_point
from app.stock.models import StockMovement


class Policy(StrEnum):
    REFERENCE = "ponto_de_reposicao"
    EXPECTED_GAIN = "ganho_esperado"


# Escolhidos com demanda sintética (docs/previsao.md). Refazer com dados reais.
SAFETY = 4.0
IDLE_COST = 0.005


@dataclass
class Suggestion:
    product_id: int
    supplier_id: int
    quantity: int
    unit_cost: Decimal
    position: int


def suggest(db: Session, budget: Decimal, policy: Policy) -> list[Suggestion]:
    """O que comprar hoje. Só sugere: quem cria o pedido de compra é uma pessoa."""
    rows = db.execute(
        select(Product, SupplyTerm)
        .join(SupplyTerm, SupplyTerm.product_id == Product.id)
        .order_by(Product.id)
    ).all()
    if not rows:
        return []
    ids = [product.id for product, _ in rows]
    stock = np.array([product.stock for product, _ in rows])
    sales, in_stock = _history(db, ids, stock)
    situation = Situation(
        sales=sales,
        in_stock=in_stock,
        position=stock + _incoming(db, ids),
        lead_days=np.array([term.lead_days for _, term in rows]),
        lot=np.array([term.lot for _, term in rows]),
        cost=np.array([float(term.unit_cost) for _, term in rows]),
        margin=np.array([float(p.price - term.unit_cost) for p, term in rows]),
        budget=float(budget),
    )
    if policy == Policy.EXPECTED_GAIN:
        quantities = expected_gain(situation, IDLE_COST)
    else:
        quantities = reorder_point(situation, SAFETY)
    return [
        Suggestion(product.id, term.supplier_id, int(quantity), term.unit_cost, int(position))
        for (product, term), quantity, position in zip(
            rows, quantities, situation.position, strict=True
        )
        if quantity
    ]


def _history(db: Session, ids: list[int], stock: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Vendas por dia, até ontem, e em quais dias o produto terminou com saldo."""
    first = today() - timedelta(days=HISTORY_DAYS)
    index = {product_id: i for i, product_id in enumerate(ids)}

    def table(moment, product_id, quantity, *conditions, source) -> np.ndarray:
        day = cast(func.timezone(WAREHOUSE_TIMEZONE.key, moment), Date)
        result = np.zeros((len(ids), HISTORY_DAYS + 1))  # a última coluna é hoje
        for product, when, total in db.execute(
            select(product_id, day, func.sum(quantity))
            .select_from(source)
            .where(product_id.in_(ids), day >= first, *conditions)
            .group_by(product_id, day)
        ):
            result[index[product], (when - first).days] = total
        return result

    sales = table(
        Order.created_at,
        OrderItem.product_id,
        OrderItem.quantity,
        Order.status != OrderStatus.CANCELLED,
        source=OrderItem.__table__.join(Order.__table__),
    )
    moved = table(
        StockMovement.created_at,
        StockMovement.product_id,
        StockMovement.quantity,
        source=StockMovement,
    )
    # O livro permite voltar no tempo: saldo de ontem é o de hoje menos o que entrou hoje.
    later = np.cumsum(moved[:, ::-1], axis=1)[:, ::-1][:, 1:]
    return sales[:, :-1], (stock[:, None] - later) > 0


def _incoming(db: Session, ids: list[int]) -> np.ndarray:
    remaining = dict(
        db.execute(
            select(
                PurchaseLine.product_id, func.sum(PurchaseLine.quantity - PurchaseLine.received)
            )
            .join(PurchaseOrder)
            .where(
                PurchaseOrder.status == PurchaseStatus.OPEN, PurchaseLine.product_id.in_(ids)
            )
            .group_by(PurchaseLine.product_id)
        ).all()
    )
    return np.array([int(remaining.get(product_id, 0)) for product_id in ids])
