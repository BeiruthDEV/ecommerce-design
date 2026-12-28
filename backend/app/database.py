import os
from pathlib import Path
from typing import Annotated

from dotenv import load_dotenv
from pydantic import Field
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

BACKEND = Path(__file__).resolve().parents[1]

load_dotenv(BACKEND / ".env")

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    # Sem valor padrão: um banco errado em silêncio é pior do que não subir.
    raise RuntimeError("Defina DATABASE_URL (veja backend/.env.example).")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autoflush=False)

# Limites do INTEGER do PostgreSQL: fora deles a consulta falha com erro 500.
RecordId = Annotated[int, Field(ge=1, le=2**31 - 1)]


class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as db:
        yield db
