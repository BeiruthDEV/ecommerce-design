from datetime import timedelta

from fastapi import HTTPException

from app.config import RESERVATION_SECONDS

_ALIASES = {
    "cartao": "cartao",
    "cartao_credito": "cartao",
    "credit_card": "cartao",
    "pix": "pix",
    "boleto": "boleto",
}

# Por quanto tempo o estoque espera o pagamento. O boleto leva dias para compensar:
# é o meio que mais prende estoque sem garantia de venda.
_RESERVATIONS = {
    "cartao": timedelta(minutes=15),
    "pix": timedelta(minutes=30),
    "boleto": timedelta(days=3),
}


def normalize_method(name: str) -> str:
    method = _ALIASES.get(name.strip().lower())
    if not method:
        raise HTTPException(status_code=400, detail="Forma de pagamento invalida")
    return method


def reservation_for(method: str) -> timedelta:
    if RESERVATION_SECONDS:
        return timedelta(seconds=RESERVATION_SECONDS)
    return _RESERVATIONS[method]
