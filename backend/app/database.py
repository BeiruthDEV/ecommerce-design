from datetime import UTC, datetime
from typing import Annotated

from pydantic import Field, StringConstraints
from sqlalchemy import DateTime, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import DATABASE_URL

# Uma por thread do FastAPI (40). O PostgreSQL aceita 100, e o worker também usa algumas.
MAX_CONNECTIONS = 40

engine = create_engine(
    DATABASE_URL,
    connect_args={"options": "-c timezone=UTC"},
    # Testa a conexão antes de usar: as do pool morrem quando o banco reinicia.
    pool_pre_ping=True,
    pool_size=MAX_CONNECTIONS,
    max_overflow=0,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False)

# Limites do INTEGER do PostgreSQL: fora deles a consulta falha com erro 500.
MAX_INTEGER = 2**31 - 1
RecordId = Annotated[int, Field(ge=1, le=MAX_INTEGER)]


def text_field(min_length: int, max_length: int) -> StringConstraints:
    # Remove os espaços das pontas antes de medir: "   " não vale como nome.
    # O PostgreSQL não guarda NUL em texto, por isso o pattern o recusa.
    return StringConstraints(
        strip_whitespace=True,
        min_length=min_length,
        max_length=max_length,
        pattern=r"^[^\x00]*$",
    )


# Instante com fuso: expirar reserva compara horários e não pode depender do servidor.
Timestamp = DateTime(timezone=True)


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as db:
        yield db
