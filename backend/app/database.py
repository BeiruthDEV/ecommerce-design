import os
from pathlib import Path
from typing import Annotated

from dotenv import load_dotenv
from pydantic import Field
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

BACKEND = Path(__file__).resolve().parents[1]

load_dotenv(BACKEND / ".env")

engine = create_engine(
    os.getenv("DATABASE_URL", f"sqlite:///{BACKEND / 'ecommerce.db'}"),
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False)

# Limites do INTEGER do PostgreSQL: fora deles a consulta falha com erro 500.
RecordId = Annotated[int, Field(ge=1, le=2**31 - 1)]


class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as db:
        yield db
