from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.database import get_db
from app.money import Money
from app.replenishment.service import Policy, suggest

router = APIRouter(
    prefix="/replenishment", tags=["replenishment"], dependencies=[Depends(require_admin)]
)


class SuggestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_id: int
    supplier_id: int
    quantity: int
    unit_cost: Money
    position: int


@router.get("/suggestions", response_model=list[SuggestionResponse])
def suggestions(
    budget: Annotated[Decimal, Query(ge=0, max_digits=12, decimal_places=2)],
    policy: Policy = Policy.REFERENCE,
    db: Session = Depends(get_db),
):
    return suggest(db, budget, policy)
