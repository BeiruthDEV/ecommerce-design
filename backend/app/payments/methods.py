"""Meios de pagamento simulados, todos com a mesma interface."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from fastapi import HTTPException

from app.money import to_cents

CREDIT_CARD_LIMIT = Decimal("12000")


@dataclass
class PaymentResult:
    success: bool
    status: str
    message: str


class PaymentMethod(Protocol):
    def pay(self, order_id: int, total: Decimal) -> PaymentResult: ...


class CreditCardPayment:
    def pay(self, order_id: int, total: Decimal) -> PaymentResult:
        if total > CREDIT_CARD_LIMIT:
            return PaymentResult(
                success=False,
                status="recusado",
                message="Cartao recusado: valor acima do limite simulado.",
            )
        return PaymentResult(
            success=True,
            status="aprovado",
            message="Pagamento aprovado no cartao de credito simulado.",
        )


class PixPayment:
    def pay(self, order_id: int, total: Decimal) -> PaymentResult:
        code = f"PIX-ECO-{order_id:06d}-{to_cents(total)}"
        return PaymentResult(
            success=True,
            status="pendente",
            message=f"Codigo Pix gerado: {code}",
        )


class BoletoPayment:
    def pay(self, order_id: int, total: Decimal) -> PaymentResult:
        line = f"23790.0000 {order_id:06d}.000000 {to_cents(total):010d}.000000 1"
        return PaymentResult(
            success=True,
            status="pendente",
            message=f"Linha digitavel do boleto: {line}",
        )


PAYMENT_METHODS: dict[str, PaymentMethod] = {
    "cartao": CreditCardPayment(),
    "cartao_credito": CreditCardPayment(),
    "credit_card": CreditCardPayment(),
    "pix": PixPayment(),
    "boleto": BoletoPayment(),
}


def get_payment_method(name: str) -> PaymentMethod:
    method = PAYMENT_METHODS.get(name.strip().lower())
    if not method:
        raise HTTPException(status_code=400, detail="Forma de pagamento invalida")
    return method
