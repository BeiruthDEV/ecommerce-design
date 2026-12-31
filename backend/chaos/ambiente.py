"""Sobe um ambiente isolado com Docker Compose e derruba partes dele."""

import os
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PROJETO = "ecommerce-caos"

API = "http://127.0.0.1:8100"
GATEWAY = "http://127.0.0.1:9100"
BANCO = "postgresql://ecommerce:ecommerce@127.0.0.1:5434/ecommerce"
TOKEN = "admin-caos"


class Ambiente:
    def __init__(self, reserva_s: int, compose_extra: list[str]):
        arquivos = ["compose.yaml", "backend/chaos/compose.yaml", *compose_extra]
        self.comando = ["docker", "compose", "-p", PROJETO]
        for arquivo in arquivos:
            self.comando += ["-f", str(RAIZ / arquivo)]
        self.env = os.environ | {
            "RESERVATION_SECONDS": str(reserva_s),
            "GATEWAY_TIMEOUT": "1",
            "POSTGRES_PASSWORD": "ecommerce",
            "ADMIN_TOKEN": TOKEN,
        }

    def _compose(self, *args: str) -> None:
        resultado = subprocess.run(
            [*self.comando, *args], env=self.env, cwd=RAIZ, capture_output=True, text=True
        )
        if resultado.returncode:
            raise RuntimeError(f"docker compose {' '.join(args)}\n{resultado.stderr[-3000:]}")

    def subir(self) -> None:
        self.descer()
        self._compose("up", "--build", "--detach", "--wait")

    def descer(self) -> None:
        self._compose("down", "--volumes", "--remove-orphans")

    def matar(self, servico: str) -> None:
        """SIGKILL: o processo não tem chance de terminar o que estava fazendo."""
        self._compose("kill", "--signal", "SIGKILL", servico)

    def religar(self, servico: str) -> None:
        self._compose("start", servico)
