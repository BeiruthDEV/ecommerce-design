"""Cliente HTTP do gateway de pagamento."""

from dataclasses import dataclass
from decimal import Decimal

import httpx

from app.config import GATEWAY_TIMEOUT, GATEWAY_URL
from app.money import to_cents

_client = httpx.Client(base_url=GATEWAY_URL, timeout=GATEWAY_TIMEOUT)


class GatewayError(Exception):
    """Sem resposta conclusiva: a operação pode ou não ter acontecido no gateway."""


@dataclass
class Charge:
    status: str
    details: str


def create_charge(key: str, method: str, amount: Decimal) -> Charge:
    """Repetir com a mesma chave devolve a cobrança existente, sem cobrar de novo."""
    body = {"key": key, "method": method, "amount_cents": to_cents(amount)}
    return _charge(_request("POST", "/charges", json=body))


def get_charge(key: str) -> Charge | None:
    response = _request("GET", f"/charges/{key}", not_found_ok=True)
    return None if response.status_code == 404 else _charge(response)


def cancel_charge(key: str) -> Charge:
    """Impede pagamento futuro. Se já foi pago, devolve `aprovado` em vez de cancelar."""
    return _charge(_request("POST", f"/charges/{key}/cancel"))


def refund_charge(key: str, refund_key: str, amount: Decimal) -> Charge:
    """Repetir com a mesma `refund_key` não devolve de novo."""
    body = {"refund_key": refund_key, "amount_cents": to_cents(amount)}
    return _charge(_request("POST", f"/charges/{key}/refund", json=body))


def _request(method: str, url: str, not_found_ok: bool = False, **kwargs) -> httpx.Response:
    try:
        response = _client.request(method, url, **kwargs)
        if not (not_found_ok and response.status_code == 404):
            response.raise_for_status()
    except httpx.HTTPError as error:
        raise GatewayError(f"{method} {url}: {error!r}") from error
    return response


def _charge(response: httpx.Response) -> Charge:
    body = response.json()
    return Charge(status=body["status"], details=body["details"])
