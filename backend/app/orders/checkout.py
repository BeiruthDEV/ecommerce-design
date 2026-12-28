from collections import Counter
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.money import round_money
from app.orders.models import Order, OrderItem, OrderStatus, PaymentStatus
from app.orders.schemas import CheckoutRequest
from app.orders.service import lock_order, transition
from app.payments.methods import get_payment_method
from app.products.models import Product
from app.stock.models import MovementKind
from app.stock.service import record_movement

SHIPPING_FEE = Decimal("39.90")
FREE_SHIPPING_FROM = Decimal("3000")
DISCOUNT_FROM = Decimal("5000")
DISCOUNT_RATE = Decimal("0.05")


def checkout(db: Session, payload: CheckoutRequest) -> Order:
    if not payload.items:
        raise HTTPException(status_code=400, detail="Carrinho vazio")
    payment_method = get_payment_method(payload.payment_method)

    order = _create_order(db, payload)
    db.commit()

    # Fora da transação: a chamada ao gateway pode demorar e não deve segurar travas.
    payment = payment_method.pay(order.id, order.total)

    order = lock_order(db, order.id)
    order.payment_status = payment.status
    order.payment_details = payment.message
    if not payment.success:
        transition(db, order, OrderStatus.CANCELLED)
    elif payment.status == PaymentStatus.APPROVED:
        transition(db, order, OrderStatus.PAID)
    db.commit()
    return order


def _create_order(db: Session, payload: CheckoutRequest) -> Order:
    """Grava pedido, itens e baixa de estoque na mesma transação: ou tudo, ou nada."""
    order = Order(
        customer_name=payload.customer_name,
        customer_email=payload.customer_email,
        address=payload.address,
        payment_method=payload.payment_method,
        payment_status=PaymentStatus.PENDING,
        payment_details="Pagamento ainda nao processado.",
        status=OrderStatus.PENDING,
        subtotal=Decimal(0),
        shipping=Decimal(0),
        discount=Decimal(0),
        total=Decimal(0),
    )
    db.add(order)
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
