from sqlalchemy import Row, update
from sqlalchemy.orm import Session

from app.products.models import Product
from app.stock.models import MovementKind, StockMovement


def record_movement(
    db: Session,
    product_id: int,
    quantity: int,
    kind: MovementKind,
    order_id: int | None = None,
    receipt_id: int | None = None,
    note: str | None = None,
) -> Row | None:
    """Altera o saldo e grava a movimentação na mesma transação.

    É o único caminho para mudar `products.stock`. A condição e a conta ficam no
    UPDATE: quem chega depois espera a trava da linha e relê o saldo já atualizado.
    Devolve id, nome e preço do produto, ou None se o produto não existe ou o saldo
    não basta.
    """
    product = db.execute(
        update(Product)
        .where(Product.id == product_id, Product.stock + quantity >= 0)
        .values(stock=Product.stock + quantity)
        .returning(Product.id, Product.name, Product.price)
    ).one_or_none()
    if product:
        db.add(
            StockMovement(
                product_id=product_id,
                order_id=order_id,
                receipt_id=receipt_id,
                kind=kind,
                quantity=quantity,
                note=note,
            )
        )
    return product
