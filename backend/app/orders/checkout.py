import hashlib
import logging
from collections import Counter
from datetime import timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.money import round_money
from app.orders.models import Order, OrderItem, OrderStatus, PaymentStatus
from app.orders.schemas import CheckoutRequest
from app.outbox.models import TaskKind
from app.outbox.service import LEASE, complete, enqueue
from app.payments.gateway import GatewayError
from app.payments.methods import normalize_method, reservation_for
from app.payments.service import request_charge
from app.products.models import Product
from app.stock.models import MovementKind
from app.stock.service import record_movement

SHIPPING_FEE = Decimal("39.90")
FREE_SHIPPING_FROM = Decimal("3000")
DISCOUNT_FROM = Decimal("5000")
DISCOUNT_RATE = Decimal("0.05")

logger = logging.getLogger(__name__)


def checkout(
    db: Session, payload: CheckoutRequest, idempotency_key: str | None = None
) -> tuple[Order, bool]:
    """Devolve o pedido e se ele foi criado agora (False: repetição da mesma compra)."""
    if not payload.items:
        raise HTTPException(status_code=400, detail="Carrinho vazio")
    method = normalize_method(payload.payment_method)
    request_hash = hashlib.sha256(payload.model_dump_json().encode()).hexdigest()

    try:
        order = _create_order(db, payload, method, idempotency_key, request_hash)
    except IntegrityError:
        db.rollback()
        return _previous_order(db, idempotency_key, request_hash), False

    # A cobrança é gravada junto com o pedido. Se o processo cair a partir daqui, o
    # worker a executa; o prazo evita que ele concorra com a tentativa logo abaixo.
    charge_task = enqueue(db, TaskKind.CHARGE, order.id, delay=LEASE)
    reservation = reservation_for(method)
    enqueue(
        db,
        TaskKind.CHECK,
        order.id,
        delay=reservation - min(timedelta(minutes=1), reservation / 5),
    )
    db.commit()

    # Tenta já, para o cliente saber na hora se o cartão passou.
    task_id = charge_task.id
    try:
        request_charge(db, order.id)
        complete(db, task_id)
        db.commit()
    except GatewayError as error:
        db.rollback()
        logger.warning("pedido %s sem resposta do gateway: %s", order.id, error)
    return order, True


def _previous_order(db: Session, idempotency_key: str | None, request_hash: str) -> Order:
    order = db.scalar(select(Order).where(Order.idempotency_key == idempotency_key))
    if order.request_hash != request_hash:
        raise HTTPException(
            status_code=422, detail="Idempotency-Key ja usada em uma compra diferente"
        )
    return order


def _create_order(
    db: Session,
    payload: CheckoutRequest,
    method: str,
    idempotency_key: str | None,
    request_hash: str,
) -> Order:
    """Grava pedido, itens e baixa de estoque na mesma transação: ou tudo, ou nada."""
    order = Order(
        customer_name=payload.customer_name,
        customer_email=payload.customer_email,
        address=payload.address,
        payment_method=method,
        payment_status=PaymentStatus.PENDING,
        payment_details="Pagamento em processamento.",
        status=OrderStatus.PENDING,
        reserved_until=func.now() + reservation_for(method),
        idempotency_key=idempotency_key,
        request_hash=request_hash,
        subtotal=Decimal(0),
        shipping=Decimal(0),
        discount=Decimal(0),
        total=Decimal(0),
    )
    db.add(order)
    # Antes de tocar no estoque: a chave repetida é barrada aqui pela restrição única.
    # Se a primeira compra ainda está em andamento, o PostgreSQL espera ela terminar.
    db.flush()

    quantities = Counter()
    for item in payload.items:
        quantities[item.product_id] += item.quantity

    # Sempre por id: dois carrinhos com os mesmos produtos pedem as travas na mesma
    # ordem, então um espera o outro em vez de os dois se esperarem (deadlock).
    for product_id, quantity in sorted(quantities.items()):
        product = record_movement(db, product_id, -quantity, MovementKind.SALE, order.id)
        if not product:
            _reject_item(db, product_id)
        order.items.append(
            OrderItem(
                product_id=product_id,
                product_name=product.name,
                quantity=quantity,
                unit_price=product.price,
            )
        )

    _set_totals(order)
    if payload.expected_total is not None and payload.expected_total != order.total:
        raise HTTPException(
            status_code=409,
            detail=f"O total mudou para {order.total:.2f}. Confirme antes de comprar.",
        )
    return order


def _reject_item(db: Session, product_id: int):
    name = db.query(Product.name).filter(Product.id == product_id).scalar()
    if name is None:
        raise HTTPException(status_code=404, detail="Produto do carrinho nao encontrado")
    raise HTTPException(status_code=400, detail=f"Estoque insuficiente para {name}")


def _set_totals(order: Order) -> None:
    subtotal = sum(item.unit_price * item.quantity for item in order.items)
    order.subtotal = subtotal
    order.shipping = Decimal(0) if subtotal >= FREE_SHIPPING_FROM else SHIPPING_FEE
    order.discount = (
        round_money(subtotal * DISCOUNT_RATE) if subtotal >= DISCOUNT_FROM else Decimal(0)
    )
    order.total = order.subtotal + order.shipping - order.discount
