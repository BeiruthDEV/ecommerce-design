from typing import Annotated

from pydantic import Field
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import DATABASE_URL

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autoflush=False)

# Limites do INTEGER do PostgreSQL: fora deles a consulta falha com erro 500.
RecordId = Annotated[int, Field(ge=1, le=2**31 - 1)]


class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as db:
        yield db
