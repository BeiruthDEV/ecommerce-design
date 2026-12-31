from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.database import text_field
from app.purchasing.schemas import Delivery


class Kind(StrEnum):
    CHANGE = "mudanca"
    NO_CHANGE = "sem_mudanca"
    UNCLEAR = "duvida"


class Rest(StrEnum):
    """O que acontece com as unidades que ficaram fora das entregas."""

    NONE = "nada_sobra"
    NO_DATE = "sem_data"
    CANCELLED = "cancelado"


class Change(BaseModel):
    product_id: int
    deliveries: list[Delivery] = Field(description="Todas as entregas futuras deste produto")
    rest: Rest
    quote: str = Field(
        min_length=3, max_length=300, description="Trecho copiado da mensagem, sem alterar nada"
    )


class Reading(BaseModel):
    """Tudo o que um leitor pode dizer. Não há campo de texto livre: o que ele escrevesse
    ali chegaria a quem aprova com cara de informação do sistema."""

    kind: Kind
    changes: list[Change]


class MessageRequest(BaseModel):
    text: Annotated[str, text_field(1, 2000)]


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    purchase_order_id: int
    text: str
    status: str
    proposal: Reading | None
    notes: list[str] = Field(description="Por que precisa de uma pessoa ou de aprovacao")
    reader: str
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal
    created_at: datetime
