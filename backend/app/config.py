"""Configuração por variáveis de ambiente (ou backend/.env, em desenvolvimento)."""

import os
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
