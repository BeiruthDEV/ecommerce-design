from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.database import RecordId, get_db
from app.supplier_messages import service
from app.supplier_messages.models import MessageStatus, SupplierMessage
from app.supplier_messages.reader import Reader, get_reader
from app.supplier_messages.schemas import MessageRequest, MessageResponse

router = APIRouter(tags=["supplier-messages"], dependencies=[Depends(require_admin)])


@router.post(
    "/purchase-orders/{purchase_order_id}/messages",
    response_model=MessageResponse,
    status_code=201,
)
def receive_message(
    purchase_order_id: RecordId,
    payload: MessageRequest,
    db: Session = Depends(get_db),
    reader: Reader = Depends(get_reader),
):
    """Registra o que o fornecedor escreveu e propõe a mudança no pedido."""
    return service.receive_message(db, purchase_order_id, payload.text, reader)


@router.get("/supplier-messages", response_model=list[MessageResponse])
def list_messages(status: MessageStatus | None = None, db: Session = Depends(get_db)):
    query = select(SupplierMessage).order_by(SupplierMessage.id.desc())
    if status:
        query = query.where(SupplierMessage.status == status)
    return db.scalars(query).all()


@router.post("/supplier-messages/{message_id}/approve", response_model=MessageResponse)
def approve(message_id: RecordId, db: Session = Depends(get_db)):
    return service.approve(db, message_id)


@router.post("/supplier-messages/{message_id}/dismiss", response_model=MessageResponse)
def dismiss(message_id: RecordId, db: Session = Depends(get_db)):
    return service.dismiss(db, message_id)
