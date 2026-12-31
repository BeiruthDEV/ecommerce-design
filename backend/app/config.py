"""Configuração por variáveis de ambiente (ou backend/.env, em desenvolvimento)."""

import os
from decimal import Decimal
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def _required(name: str) -> str:
    # Sem valor padrão: um banco errado ou um token previsível, em silêncio, é pior do
    # que não subir.
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Defina {name} (veja backend/.env.example).")
    return value


DATABASE_URL = _required("DATABASE_URL")
ADMIN_TOKEN = _required("ADMIN_TOKEN")

GATEWAY_URL = _required("GATEWAY_URL")
GATEWAY_TIMEOUT = float(os.getenv("GATEWAY_TIMEOUT", "3"))
WEBHOOK_SECRET = _required("WEBHOOK_SECRET")

# Zero usa o prazo de cada meio de pagamento. Serve para encurtar testes de carga.
RESERVATION_SECONDS = int(os.getenv("RESERVATION_SECONDS", "0"))
WORKER_THREADS = int(os.getenv("WORKER_THREADS", "4"))

# "regras" funciona sem rede nem custo; "claude" exige as três variáveis LLM_ e a chave.
SUPPLIER_READER = os.getenv("SUPPLIER_READER") or "regras"
LLM_MODEL = os.getenv("LLM_MODEL") or ""
# Dólares por milhão de tokens. Ficam fora do código porque mudam com o modelo.
LLM_INPUT_PRICE = Decimal(os.getenv("LLM_INPUT_PRICE") or 0)
LLM_OUTPUT_PRICE = Decimal(os.getenv("LLM_OUTPUT_PRICE") or 0)
# Remarcações abaixo deste valor em reais dispensam aprovação. Zero: tudo é aprovado.
AUTO_APPLY_LIMIT = Decimal(os.getenv("AUTO_APPLY_LIMIT") or 0)
