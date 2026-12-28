"""Reúne os modelos para que Base.metadata conheça todas as tabelas."""

from app.notifications.models import Notification
from app.orders.models import Order, OrderItem
from app.products.models import Product

__all__ = ["Notification", "Order", "OrderItem", "Product"]
