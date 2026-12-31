"""O contrato de quem lê mensagens. O resto do sistema não sabe qual provedor está por trás."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache
from typing import Protocol, TypedDict

from app import config
from app.supplier_messages.schemas import Reading


class OpenLine(TypedDict):
    product_id: int
    name: str
    quantity: int
    expected_on: str


@dataclass(frozen=True)
class ReadResult:
    reading: Reading | None  # None: não houve leitura aproveitável
    problem: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: Decimal = Decimal(0)


class Reader(Protocol):
    name: str

    def read(self, text: str, lines: list[OpenLine], today: date) -> ReadResult: ...


@lru_cache
def get_reader() -> Reader:
    if config.SUPPLIER_READER == "claude":
        from app.supplier_messages.claude import ClaudeReader

        return ClaudeReader(config.LLM_MODEL, config.LLM_INPUT_PRICE, config.LLM_OUTPUT_PRICE)
    if config.SUPPLIER_READER == "regras":
        from app.supplier_messages.rules import RuleReader

        return RuleReader()
    raise RuntimeError(f"SUPPLIER_READER desconhecido: {config.SUPPLIER_READER}")
