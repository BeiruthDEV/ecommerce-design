from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.orders.models import Order, OrderStatus, PaymentStatus
from app.orders.service import get_order, lock_order, request_refund, transition
from app.payments import gateway
from app.payments.gateway import GatewayError
from app.payments.models import Refund


def apply_payment(db: Session, order: Order, status: str, details: str | None = None) -> None:
    """Leva ao pedido o que o gateway informou. Exige o pedido travado.

    Só avança: uma notícia repetida ou atrasada não encontra transição e é ignorada.
    Por isso webhook, consulta e resposta da cobrança podem chegar em qualquer ordem.
    """
    current = order.payment_status
    if status == PaymentStatus.APPROVED and current in (
        PaymentStatus.PENDING,
        PaymentStatus.CANCELLED,
    ):
        order.payment_details = details or order.payment_details
        if order.status == OrderStatus.PENDING:
            order.payment_status = PaymentStatus.APPROVED
            transition(db, order, OrderStatus.PAID)
        else:
            # O pedido já foi cancelado e o estoque pode ter sido vendido a outro.
            request_refund(db, order, order.total)
    elif current == PaymentStatus.PENDING and status in (
        PaymentStatus.REFUSED,
        PaymentStatus.CANCELLED,
    ):
        order.payment_status = status
        order.payment_details = details or order.payment_details
        if order.status == OrderStatus.PENDING:
            transition(db, order, OrderStatus.CANCELLED)
    elif current == PaymentStatus.PENDING and status == PaymentStatus.PENDING:
        order.payment_details = details or order.payment_details
    elif current == PaymentStatus.REFUND_PENDING and status == PaymentStatus.REFUNDED:
        order.payment_status = PaymentStatus.REFUNDED


# As funções abaixo chamam o gateway sem transação aberta, para não segurar travas
# durante a espera da rede. Não fazem commit do resultado: quem chama grava, junto,
# que a tarefa terminou.


def request_charge(db: Session, order_id: int) -> None:
    order = get_order(db, order_id)
    if not _awaiting_payment(order):
        return
    key, method, total = order.payment_key, order.payment_method, order.total
    db.commit()
    try:
        charge = gateway.create_charge(key, method, total)
    except GatewayError:
        # Sem resposta não significa sem cobrança: pergunta antes de concluir algo.
        charge = gateway.get_charge(key)
        if charge is None:
            raise
    apply_payment(db, lock_order(db, order_id), charge.status, charge.details)


def check_charge(db: Session, order_id: int) -> None:
    """Última consulta antes de a reserva expirar, caso o webhook tenha se perdido."""
    order = get_order(db, order_id)
    if not _awaiting_payment(order):
        return
    key = order.payment_key
    db.commit()
    charge = gateway.get_charge(key)
    if charge:
        apply_payment(db, lock_order(db, order_id), charge.status, charge.details)


def close_charge(db: Session, order_id: int) -> None:
    """Encerra a cobrança de um pedido cancelado; se já foi paga, segue para estorno."""
    key = get_order(db, order_id).payment_key
    db.commit()
    charge = gateway.cancel_charge(key)
    apply_payment(db, lock_order(db, order_id), charge.status)


def refund_charge(db: Session, order_id: int) -> None:
    """Envia todos os estornos do pedido ainda não confirmados."""
    key = get_order(db, order_id).payment_key
    refunds = db.execute(
        select(Refund.id, Refund.key, Refund.amount)
        .where(Refund.order_id == order_id, Refund.done_at.is_(None))
        .order_by(Refund.id)
    ).all()
    db.commit()
    if not refunds:
        return
    for refund in refunds:
        charge = gateway.refund_charge(key, refund.key, refund.amount)
    order = lock_order(db, order_id)
    db.execute(
        update(Refund)
        .where(Refund.id.in_([refund.id for refund in refunds]))
        .values(done_at=func.now())
    )
    apply_payment(db, order, charge.status)


def _awaiting_payment(order: Order) -> bool:
    return (
        order.status == OrderStatus.PENDING and order.payment_status == PaymentStatus.PENDING
    )
