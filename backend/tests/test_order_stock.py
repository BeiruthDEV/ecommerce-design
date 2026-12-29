"""Estoque ao recusar, cancelar e reativar pedidos. Rodar em backend/: python -m unittest"""

import os
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

# O Singleton le DATABASE_URL ao ser importado: o banco de teste precisa ser definido antes.
_folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_folder.name) / 'test.db'}"

from fastapi import HTTPException  # noqa: E402

from app.config.database_singleton import Base, database  # noqa: E402
from app.models import Notification, Product  # noqa: E402
from app.patterns.facade.checkout_facade import CheckoutFacade  # noqa: E402
from app.schemas.checkout_schema import CheckoutRequest  # noqa: E402
from app.services.order_service import OrderService  # noqa: E402


class OrderStockTest(unittest.TestCase):
    def setUp(self):
        Base.metadata.drop_all(bind=database.engine)
        Base.metadata.create_all(bind=database.engine)
        self.db = database.SessionLocal()
        self.db.add_all(
            [
                Product(id=1, name="Notebook", description="Notebook", price=6899.9, stock=5),
                Product(id=2, name="Headset", description="Headset", price=399.9, stock=5),
            ]
        )
        self.db.commit()
        # O observer de console imprime a cada mudanca de status.
        silence = redirect_stdout(StringIO())
        silence.__enter__()
        self.addCleanup(silence.__exit__, None, None, None)
        self.addCleanup(self.db.close)

    def checkout(self, method, *items):
        payload = CheckoutRequest(
            customer_name="Maria Souza",
            customer_email="maria@email.com",
            address="Rua das Flores, 123",
            payment_method=method,
            items=[{"product_id": product_id, "quantity": quantity} for product_id, quantity in items],
        )
        return CheckoutFacade(self.db).checkout(payload)

    def stock(self):
        with database.SessionLocal() as other:
            return [product.stock for product in other.query(Product).order_by(Product.id)]

    def set_status(self, order, status):
        return OrderService(self.db).update_status(order.id, status)

    def test_paid_order_keeps_the_stock_reserved(self):
        order = self.checkout("cartao", (2, 2))
        self.assertEqual(order.status, "Pago")
        self.assertEqual(self.stock(), [5, 3])

    def test_declined_card_returns_the_stock(self):
        order = self.checkout("cartao", (1, 2), (2, 1))
        self.assertEqual(order.status, "Cancelado")
        self.assertEqual(self.stock(), [5, 5])

    def test_manual_cancellation_returns_every_item(self):
        order = self.checkout("pix", (1, 1), (2, 3))
        self.assertEqual(self.stock(), [4, 2])
        self.set_status(order, "Cancelado")
        self.assertEqual(self.stock(), [5, 5])

    def test_cancelling_twice_returns_only_once(self):
        order = self.checkout("pix", (2, 3))
        self.set_status(order, "Cancelado")
        self.set_status(order, "Cancelado")
        self.assertEqual(self.stock(), [5, 5])

    def test_other_status_changes_do_not_touch_the_stock(self):
        order = self.checkout("pix", (2, 3))
        for status in ("Pago", "Enviado", "Entregue"):
            self.set_status(order, status)
        self.assertEqual(self.stock(), [5, 2])

    def test_reactivating_reserves_the_stock_again(self):
        order = self.checkout("pix", (2, 3))
        self.set_status(order, "Cancelado")
        self.set_status(order, "Pendente")
        self.assertEqual(self.stock(), [5, 2])

    def test_reactivating_without_stock_is_refused_and_changes_nothing(self):
        order = self.checkout("pix", (1, 1), (2, 3))
        self.set_status(order, "Cancelado")
        self.checkout("pix", (2, 4))
        notifications = self.db.query(Notification).count()

        with self.assertRaises(HTTPException) as refused:
            self.set_status(order, "Pago")

        self.assertEqual(refused.exception.status_code, 400)
        self.assertEqual(refused.exception.detail, "Estoque insuficiente para Headset")
        self.assertEqual(self.stock(), [5, 1])
        self.assertEqual(OrderService(self.db).get_order(order.id).status, "Cancelado")
        self.assertEqual(self.db.query(Notification).count(), notifications)


if __name__ == "__main__":
    unittest.main()
