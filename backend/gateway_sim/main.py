"""Gateway de pagamento simulado.

Faz o papel de uma empresa externa: roda em outro processo, guarda o próprio estado
em memória e falha de propósito. Não faz parte do sistema e não importa nada de `app`.

O que ele promete, como os gateways reais:
- a mesma chave nunca gera duas cobranças;
- cancelar uma chave impede que ela seja cobrada depois;
- repetir um estorno com a mesma chave devolve o dinheiro uma vez;
- a soma dos estornos nunca passa do valor cobrado.
"""

import hashlib
import hmac
import json
import os
import random
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Annotated, Literal

import httpx
from fastapi import Body, FastAPI, HTTPException
from pydantic import BaseModel

CREDIT_CARD_LIMIT_CENTS = 12_000_00

Behavior = Literal[
    "ok",
    "erro",  # responde 500 sem cobrar
    "perder_pedido",  # não cobra e não responde a tempo
    "perder_resposta",  # cobra, mas não responde a tempo
]


class Settings(BaseModel):
    """Probabilidades de falha. Com a mesma semente, a sequência sorteada é a mesma."""

    seed: int = 0
    latency_ms: tuple[int, int] = (0, 0)
    hang_ms: int = 5000
    p_error: float = 0
    p_lose_request: float = 0
    p_lose_response: float = 0
    p_refuse: float = 0
    p_webhook_lost: float = 0
    p_webhook_duplicated: float = 0
    webhook_delay_ms: tuple[int, int] = (0, 0)
    webhook_url: str | None = os.getenv("WEBHOOK_URL")


class ChargeRequest(BaseModel):
    key: str
    method: Literal["cartao", "pix", "boleto"]
    amount_cents: int


class RefundRequest(BaseModel):
    refund_key: str
    amount_cents: int


class Gateway:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.webhooks = ThreadPoolExecutor(16)
        self.charges: dict[str, dict] = {}
        self.refund_keys: set[str] = set()
        self.configure(Settings())

    def configure(self, settings: Settings) -> None:
        with self.lock:
            self.settings = settings
            self.random = random.Random(settings.seed)
            self.next_behaviors: list[Behavior] = []

    def draw_behavior(self) -> tuple[Behavior, float]:
        with self.lock:
            s = self.settings
            latency = self.random.uniform(*s.latency_ms) / 1000
            if self.next_behaviors:
                return self.next_behaviors.pop(0), latency
            draw = self.random.random()
            for behavior, probability in (
                ("erro", s.p_error),
                ("perder_pedido", s.p_lose_request),
                ("perder_resposta", s.p_lose_response),
            ):
                if draw < probability:
                    return behavior, latency
                draw -= probability
            return "ok", latency

    def run(self, action):
        """Executa uma chamada recebida, com a falha sorteada para ela."""
        behavior, latency = self.draw_behavior()
        time.sleep(latency)
        if behavior == "erro":
            raise HTTPException(500, "Falha simulada")
        if behavior == "perder_pedido":
            time.sleep(self.settings.hang_ms / 1000)
            raise HTTPException(504, "Pedido perdido")
        result = action()
        if behavior == "perder_resposta":
            time.sleep(self.settings.hang_ms / 1000)
        return result

    def charge(self, request: ChargeRequest) -> dict:
        with self.lock:
            existing = self.charges.get(request.key)
            if existing:
                return dict(existing)
            number = f"{len(self.charges) + 1:06d}"
            cents = request.amount_cents
            if request.method == "cartao":
                refused = (
                    cents > CREDIT_CARD_LIMIT_CENTS
                    or self.random.random() < self.settings.p_refuse
                )
                status = "recusado" if refused else "aprovado"
                details = f"Cartao {status} pelo gateway simulado."
            elif request.method == "pix":
                status, details = "pendente", f"Codigo Pix gerado: PIX-ECO-{number}-{cents}"
            else:
                line = f"23790.0000 {number}.000000 {cents:010d}.000000 1"
                status, details = "pendente", f"Linha digitavel do boleto: {line}"
            charge = {
                "key": request.key,
                "status": status,
                "details": details,
                "amount_cents": cents,
                "captures": int(status == "aprovado"),
                "refunds": 0,
                "refunded_cents": 0,
            }
            self.charges[request.key] = charge
            return dict(charge)

    def pay(self, key: str) -> dict:
        """O cliente pagou o Pix ou o boleto."""
        with self.lock:
            charge = self._get(key)
            if charge["status"] != "pendente":
                raise HTTPException(409, f"Cobranca {charge['status']}")
            charge["status"] = "aprovado"
            charge["captures"] += 1
            return dict(charge)

    def cancel(self, key: str) -> dict:
        """Encerra a cobrança se ainda não foi paga e devolve o estado que ficou."""
        with self.lock:
            charge = self.charges.setdefault(
                key,
                {
                    "key": key,
                    "status": "cancelado",
                    "details": "Cancelada antes de ser criada.",
                    "amount_cents": 0,
                    "captures": 0,
                    "refunds": 0,
                    "refunded_cents": 0,
                },
            )
            if charge["status"] == "pendente":
                charge["status"] = "cancelado"
            return dict(charge)

    def refund(self, key: str, request: RefundRequest) -> dict:
        with self.lock:
            charge = self._get(key)
            if request.refund_key not in self.refund_keys:
                refunded = charge["refunded_cents"] + request.amount_cents
                if charge["status"] != "aprovado" or refunded > charge["amount_cents"]:
                    raise HTTPException(409, f"Estorno recusado: cobranca {charge['status']}")
                self.refund_keys.add(request.refund_key)
                charge["refunds"] += 1
                charge["refunded_cents"] = refunded
                if refunded == charge["amount_cents"]:
                    charge["status"] = "estornado"
            return dict(charge)

    def get(self, key: str) -> dict:
        with self.lock:
            return dict(self._get(key))

    def _get(self, key: str) -> dict:
        if key not in self.charges:
            raise HTTPException(404, "Cobranca nao encontrada")
        return self.charges[key]

    def send_webhook(self, charge: dict) -> None:
        with self.lock:
            s = self.settings
            if not s.webhook_url or self.random.random() < s.p_webhook_lost:
                return
            copies = 2 if self.random.random() < s.p_webhook_duplicated else 1
            delays = [self.random.uniform(*s.webhook_delay_ms) / 1000 for _ in range(copies)]
        for delay in delays:
            self.webhooks.submit(self._deliver, s.webhook_url, charge, delay)

    @staticmethod
    def _deliver(url: str, charge: dict, delay: float) -> None:
        time.sleep(delay)
        body = json.dumps(
            {"event_id": str(uuid.uuid4()), "key": charge["key"], "status": charge["status"]}
        ).encode()
        secret = os.environ["WEBHOOK_SECRET"].encode()
        signature = hmac.new(secret, body, hashlib.sha256).hexdigest()
        # Entrega até 3 vezes; depois desiste, e o sistema precisa se virar sem o aviso.
        for _ in range(3):
            try:
                if httpx.post(
                    url, content=body, headers={"X-Signature": signature}, timeout=5
                ).is_success:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.5)


gateway = Gateway()
app = FastAPI(title="Gateway de pagamento simulado")


@app.get("/")
def health():
    return {"status": "ok"}


@app.post("/charges")
def create_charge(request: ChargeRequest):
    return gateway.run(lambda: gateway.charge(request))


@app.get("/charges/{key}")
def get_charge(key: str):
    return gateway.run(lambda: gateway.get(key))


@app.post("/charges/{key}/cancel")
def cancel_charge(key: str):
    return gateway.run(lambda: gateway.cancel(key))


@app.post("/charges/{key}/refund")
def refund_charge(key: str, request: RefundRequest):
    return gateway.run(lambda: gateway.refund(key, request))


# Controle da simulação: não existe num gateway real.


@app.post("/sim/settings")
def configure(settings: Settings):
    gateway.configure(settings)


@app.delete("/sim/charges")
def clear_charges():
    with gateway.lock:
        gateway.charges.clear()
        gateway.refund_keys.clear()


@app.post("/sim/next")
def program_next(behaviors: list[Behavior]):
    gateway.next_behaviors = behaviors


@app.post("/sim/charges/{key}/pay")
def pay(key: str):
    charge = gateway.pay(key)
    gateway.send_webhook(charge)
    return charge


@app.post("/sim/pay")
def pay_by_code(details: Annotated[str, Body(embed=True)]):
    """Paga como o cliente faria: com o código Pix ou a linha do boleto que recebeu."""
    with gateway.lock:
        key = next((k for k, c in gateway.charges.items() if c["details"] == details), None)
    if key is None:
        raise HTTPException(404, "Codigo desconhecido")
    return pay(key)


@app.get("/sim/charges")
def list_charges():
    with gateway.lock:
        return [dict(charge) for charge in gateway.charges.values()]
