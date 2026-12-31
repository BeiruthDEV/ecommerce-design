"""Da mensagem à remarcação. Quem lê só propõe: as regras daqui decidem o que vale."""

from collections import Counter
from datetime import date, timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import AUTO_APPLY_LIMIT
from app.products.models import Product
from app.purchasing.models import PurchaseOrder, PurchaseStatus
from app.purchasing.schemas import ScheduleRequest
from app.purchasing.service import apply_schedule, lock_purchase_order, today
from app.supplier_messages.models import MessageStatus, SupplierMessage
from app.supplier_messages.reader import OpenLine, Reader, ReadResult
from app.supplier_messages.schemas import Change, Kind, Reading, Rest

# Acima disto a data é mais provavelmente um erro de leitura do que uma entrega.
FARTHEST_DELIVERY = timedelta(days=365)
MAX_AUTO_DELAY = timedelta(days=7)


def open_lines(db: Session, order: PurchaseOrder) -> list[OpenLine]:
    products = {line.product_id for line in order.lines}
    names = dict(
        db.execute(select(Product.id, Product.name).where(Product.id.in_(products))).all()
    )
    return [
        OpenLine(
            product_id=line.product_id,
            name=names[line.product_id],
            quantity=line.quantity - line.received,
            expected_on=line.expected_on.isoformat(),
        )
        for line in order.lines
        if line.received < line.quantity
    ]


def _squash(text: str) -> str:
    return " ".join(text.casefold().split())


def find_problems(
    reading: Reading, text: str, lines: list[OpenLine], today: date
) -> list[str]:
    """Motivos para não oferecer a leitura como proposta. Não confia em nada do leitor."""
    if reading.kind == Kind.UNCLEAR:
        return ["Mensagem ambigua ou fora do que o sistema trata"]
    if reading.kind == Kind.NO_CHANGE:
        return ["Leitura contraditoria"] if reading.changes else []
    if not reading.changes:
        return ["Leitura contraditoria"]

    problems = []
    remaining = Counter()
    for line in lines:
        remaining[line["product_id"]] += line["quantity"]
    if len({change.product_id for change in reading.changes}) < len(reading.changes):
        problems.append("Produto repetido")
    for change in reading.changes:
        product = f"Produto {change.product_id}"
        if change.product_id not in remaining:
            problems.append(f"{product}: nada a receber neste pedido")
            continue
        missing = remaining[change.product_id] - sum(d.quantity for d in change.deliveries)
        if missing < 0:
            problems.append(f"{product}: {-missing} unidade(s) acima do que falta")
        elif missing and change.rest != Rest.CANCELLED:
            problems.append(f"{product}: {missing} unidade(s) sem data")
        elif not missing and change.rest != Rest.NONE:
            problems.append(f"{product}: leitura contraditoria sobre o que sobra")
        if any(
            not today <= d.expected_on <= today + FARTHEST_DELIVERY for d in change.deliveries
        ):
            problems.append(f"{product}: data de entrega improvavel")
        if _squash(change.quote) not in _squash(text):
            problems.append(f"{product}: o trecho citado nao esta na mensagem")
    return problems


def _approval_reasons(order: PurchaseOrder, changes: list[Change]) -> list[str]:
    reasons = []
    value = Decimal(0)
    for change in changes:
        lines = [
            line
            for line in order.lines
            if line.product_id == change.product_id and line.received < line.quantity
        ]
        value += sum((line.quantity - line.received) * line.unit_cost for line in lines)
        if change.rest == Rest.CANCELLED:
            reasons.append(f"Produto {change.product_id}: cancela unidades")
        elif (
            max(d.expected_on for d in change.deliveries)
            > max(line.expected_on for line in lines) + MAX_AUTO_DELAY
        ):
            reasons.append(f"Produto {change.product_id}: atraso acima de uma semana")
    if value >= AUTO_APPLY_LIMIT:
        reasons.append(f"Envolve R$ {value:.2f}, a partir do limite de R$ {AUTO_APPLY_LIMIT:.2f}")
    return reasons


def receive_message(
    db: Session, purchase_order_id: int, text: str, reader: Reader
) -> SupplierMessage:
    order = db.get(PurchaseOrder, purchase_order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Pedido de compra nao encontrado")
    if order.status != PurchaseStatus.OPEN:
        raise HTTPException(status_code=409, detail=f"Pedido de compra {order.status}")
    lines = open_lines(db, order)
    message = SupplierMessage(
        purchase_order_id=order.id,
        text=text,
        context=lines,
        notes=["Leitura nao concluida"],
        reader=reader.name,
    )
    db.add(message)
    db.flush()
    message_id = message.id
    # Devolve a conexão ao pool: a leitura demora segundos, e segurá-la pararia as vendas.
    db.commit()

    result = reader.read(text, lines, today())

    order = lock_purchase_order(db, purchase_order_id)
    message = _lock_message(db, message_id)
    if message.status == MessageStatus.NEEDS_PERSON:  # alguém pode já tê-la dispensado
        _record(db, order, message, result)
    db.commit()
    return message


def _record(
    db: Session, order: PurchaseOrder, message: SupplierMessage, result: ReadResult
) -> None:
    message.input_tokens = result.input_tokens
    message.output_tokens = result.output_tokens
    message.cost_usd = result.cost_usd
    if not result.reading:
        message.notes = [result.problem]
        return
    reading = result.reading
    message.proposal = reading.model_dump(mode="json")
    message.notes = find_problems(reading, message.text, message.context, today())
    if open_lines(db, order) != message.context:
        message.notes = [*message.notes, "O pedido mudou durante a leitura"]
    if message.notes:
        return
    if reading.kind == Kind.NO_CHANGE:
        message.status = MessageStatus.NO_CHANGE
        return
    message.notes = _approval_reasons(order, reading.changes)
    if message.notes:
        message.status = MessageStatus.AWAITING_APPROVAL
    else:
        _apply(order, message, reading)


def _apply(order: PurchaseOrder, message: SupplierMessage, reading: Reading) -> None:
    for change in reading.changes:
        apply_schedule(
            order,
            ScheduleRequest(
                product_id=change.product_id,
                deliveries=change.deliveries,
                cancel_remaining=change.rest == Rest.CANCELLED,
                reason=f'Mensagem {message.id} do fornecedor: "{change.quote}"',
            ),
        )
    message.status = MessageStatus.APPLIED


def approve(db: Session, message_id: int) -> SupplierMessage:
    """Aplica a proposta. Repetir não tem efeito."""
    message = _find(db, message_id)
    # Pedido antes da mensagem, na mesma ordem de quem recebe.
    order = lock_purchase_order(db, message.purchase_order_id)
    message = _lock_message(db, message_id)
    if message.status == MessageStatus.APPLIED:
        return message
    if message.status != MessageStatus.AWAITING_APPROVAL:
        raise HTTPException(status_code=409, detail=f"Mensagem {message.status}")
    if open_lines(db, order) != message.context:
        # Aprovar agora desfaria um combinado mais novo, que esta proposta não conhecia.
        raise HTTPException(status_code=409, detail="O pedido mudou depois desta mensagem")
    _apply(order, message, Reading.model_validate(message.proposal))
    db.commit()
    return message


def dismiss(db: Session, message_id: int) -> SupplierMessage:
    """Encerra sem aplicar: a proposta está errada ou uma pessoa já resolveu."""
    message = _lock_message(db, message_id)
    if message.status == MessageStatus.APPLIED:
        raise HTTPException(status_code=409, detail=f"Mensagem {message.status}")
    message.status = MessageStatus.DISMISSED
    db.commit()
    return message


def _find(db: Session, message_id: int) -> SupplierMessage:
    message = db.get(SupplierMessage, message_id)
    if not message:
        raise HTTPException(status_code=404, detail="Mensagem nao encontrada")
    return message


def _lock_message(db: Session, message_id: int) -> SupplierMessage:
    message = _find(db, message_id)
    db.refresh(message, with_for_update=True)
    return message
