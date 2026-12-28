import hashlib
import hmac
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import WEBHOOK_SECRET
from app.database import get_db
from app.orders.models import Order
from app.orders.service import lock_order
from app.payments.service import apply_payment

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


class PaymentEvent(BaseModel):
    key: str
    status: Literal["pendente", "aprovado", "recusado", "cancelado", "estornado"]


async def signed_event(
    request: Request, x_signature: Annotated[str, Header()] = ""
) -> PaymentEvent:
    """A assinatura prova que o aviso veio do gateway: sem ela, qualquer um "pagaria"."""
    body = await request.body()
    expected = hmac.new(WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(x_signature.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Assinatura invalida")
    try:
        return PaymentEvent.model_validate_json(body)
    except ValidationError as error:
        raise RequestValidationError(error.errors()) from error


@router.post("/payments", status_code=204)
def payment_webhook(
    event: PaymentEvent = Depends(signed_event), db: Session = Depends(get_db)
) -> None:
    order_id = db.scalar(select(Order.id).where(Order.payment_key == event.key))
    if order_id is None:
        raise HTTPException(status_code=404, detail="Cobranca desconhecida")
    apply_payment(db, lock_order(db, order_id), event.status)
    db.commit()
