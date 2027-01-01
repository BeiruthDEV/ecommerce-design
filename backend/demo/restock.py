"""Só para a demonstração: visitantes esgotam o estoque, e ninguém vai repor à mão."""

from sqlalchemy import select

from app import models  # noqa: F401  (sem isto, faltam tabelas neste processo)
from app.database import SessionLocal
from app.products.models import Product
from app.stock.models import MovementKind
from app.stock.service import record_movement

MINIMUM, TARGET = 5, 20


def restock() -> None:
    with SessionLocal() as db:
        # A trava impede que uma venda mude o saldo entre a leitura e o ajuste.
        low = db.scalars(
            select(Product).where(Product.stock < MINIMUM).order_by(Product.id).with_for_update()
        ).all()
        for product in low:
            record_movement(
                db,
                product.id,
                TARGET - product.stock,
                MovementKind.ADJUSTMENT,
                note="reposicao da demonstracao",
            )
        db.commit()
