from fastapi import HTTPException
from sqlalchemy.orm import Session, selectinload

from app.models.order import Order
from app.models.product import Product
from app.patterns.observer.console_log_observer import ConsoleLogObserver
from app.patterns.observer.dashboard_notification_observer import DashboardNotificationObserver
from app.patterns.observer.email_notification_observer import EmailNotificationObserver
from app.patterns.observer.order_status_subject import OrderStatusSubject

CANCELLED = "Cancelado"


class OrderService:
    def __init__(self, db: Session):
        self.db = db

    def list_orders(self) -> list[Order]:
        return (
            self.db.query(Order)
            .options(selectinload(Order.items))
            .order_by(Order.created_at.desc())
            .all()
        )

    def get_order(self, order_id: int) -> Order:
        order = (
            self.db.query(Order)
            .options(selectinload(Order.items))
            .filter(Order.id == order_id)
            .first()
        )
        if not order:
            raise HTTPException(status_code=404, detail="Pedido nao encontrado")
        return order

    def update_status(self, order_id: int, status: str) -> Order:
        order = self.get_order(order_id)
        old_status = order.status
        # So a troca de estado mexe no estoque: cancelar de novo um pedido cancelado nao devolve duas vezes.
        if status == CANCELLED and old_status != CANCELLED:
            self._return_stock(order)
        elif old_status == CANCELLED and status != CANCELLED:
            self._reserve_stock(order)
        order.status = status
        if status == "Pago":
            order.payment_status = "aprovado"
        if status == CANCELLED:
            order.payment_status = "cancelado"
        self.db.commit()
        self.db.refresh(order)

        # Observer: todos os interessados sao avisados quando o status muda.
        subject = OrderStatusSubject()
        subject.attach(EmailNotificationObserver(self.db))
        subject.attach(DashboardNotificationObserver(self.db))
        subject.attach(ConsoleLogObserver())
        subject.notify(order, old_status, status)
        return self.get_order(order_id)

    def _quantities_by_product(self, order: Order) -> list[tuple[Product, int]]:
        quantities: dict[int, int] = {}
        for item in order.items:
            quantities[item.product_id] = quantities.get(item.product_id, 0) + item.quantity
        products = self.db.query(Product).filter(Product.id.in_(quantities)).all()
        return [(product, quantities[product.id]) for product in products]

    def _return_stock(self, order: Order) -> None:
        for product, quantity in self._quantities_by_product(order):
            product.stock += quantity

    def _reserve_stock(self, order: Order) -> None:
        """Reativar um pedido cancelado volta a ocupar o estoque, entao precisa haver unidades."""
        reservations = self._quantities_by_product(order)
        for product, quantity in reservations:
            if quantity > product.stock:
                raise HTTPException(
                    status_code=400,
                    detail=f"Estoque insuficiente para {product.name}",
                )
        for product, quantity in reservations:
            product.stock -= quantity
