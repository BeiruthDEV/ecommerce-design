"""Sobe o gateway simulado em outra thread e o controla pelos testes."""

import hashlib
import hmac
import json
import socket
import threading
import time

import httpx
import uvicorn

from gateway_sim.main import app as gateway_app

SEGREDO = "segredo-de-teste"


def porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class GatewayDeTeste:
    def __init__(self, porta: int, timeout_do_app: float):
        self.http = httpx.Client(base_url=f"http://127.0.0.1:{porta}", timeout=10)
        self.timeout_do_app = timeout_do_app
        self.servidor = uvicorn.Server(
            uvicorn.Config(gateway_app, host="127.0.0.1", port=porta, log_level="error")
        )
        self.thread = threading.Thread(target=self.servidor.run, daemon=True)

    def iniciar(self) -> None:
        self.thread.start()
        while not self.servidor.started:
            time.sleep(0.01)

    def parar(self) -> None:
        self.servidor.should_exit = True
        self.thread.join(timeout=5)

    def configurar(self, **opcoes) -> None:
        # "Sem resposta" dura o dobro do que o app aceita esperar.
        opcoes = {"hang_ms": int(self.timeout_do_app * 2000), "webhook_url": None} | opcoes
        self.http.post("/sim/settings", json=opcoes).raise_for_status()

    def limpar(self) -> None:
        self.http.delete("/sim/charges").raise_for_status()

    def programar(self, *comportamentos: str) -> None:
        """Define o que acontece nas próximas chamadas, na ordem."""
        self.http.post("/sim/next", json=comportamentos).raise_for_status()

    def cobrancas(self) -> list[dict]:
        return self.http.get("/sim/charges").json()

    def cobranca(self) -> dict:
        (unica,) = self.cobrancas()
        return unica

    def cliente_paga(self) -> dict:
        resposta = self.http.post(f"/sim/charges/{self.cobranca()['key']}/pay")
        resposta.raise_for_status()
        return resposta.json()


def assinar(corpo: bytes, segredo: str = SEGREDO) -> dict[str, str]:
    return {"X-Signature": hmac.new(segredo.encode(), corpo, hashlib.sha256).hexdigest()}


def evento(chave: str, status: str) -> bytes:
    return json.dumps({"event_id": "evt", "key": chave, "status": status}).encode()
