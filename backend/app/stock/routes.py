from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.database import MAX_INTEGER, RecordId, get_db, text_field
from app.stock.counting import count_stock

router = APIRouter(prefix="/products", tags=["stock"], dependencies=[Depends(require_admin)])


class CountRequest(BaseModel):
    # Tudo que está no prédio: prateleira, caixas em separação e itens a recolocar.
    counted: int = Field(ge=0, le=MAX_INTEGER)
    reason: Annotated[str, text_field(3, 200)]


class CountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    expected: int
    counted: int
    difference: int
    cancelled_orders: list[int]


@router.post("/{product_id}/counts", response_model=CountResponse)
def count(product_id: RecordId, payload: CountRequest, db: Session = Depends(get_db)):
    return count_stock(db, product_id, payload.counted, payload.reason)
