"""Regra única para dinheiro: Decimal com duas casas, arredondado em um só lugar."""

from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from pydantic import PlainSerializer
from sqlalchemy import Numeric

CENT = Decimal("0.01")

MoneyColumn = Numeric(12, 2)

# No JSON o valor continua sendo número, como o cliente já espera. A conversão
# acontece só na saída: nenhuma conta é feita com float.
Money = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]


def round_money(value: Decimal) -> Decimal:
    """Arredonda para centavos; meio centavo sobe (o padrão do Decimal vai ao par)."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def to_cents(value: Decimal) -> int:
    return int(round_money(value) * 100)
