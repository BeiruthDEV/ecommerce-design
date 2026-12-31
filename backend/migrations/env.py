"""Ambiente do Alembic: usa a mesma engine e os mesmos modelos do app."""

from alembic import context

from app import models  # noqa: F401  (registra as tabelas em Base.metadata)
from app.database import Base, engine

if context.is_offline_mode():
    raise SystemExit("Modo offline (--sql) não suportado: as migrações rodam com o banco no ar.")

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
