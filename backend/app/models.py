"""Reúne os modelos para que Base.metadata conheça todas as tabelas."""

from app.notifications.models import Notification
from app.orders.models import Order, OrderItem, OrderReturn, OrderReturnItem
from app.outbox.models import OutboxTask
from app.payments.models import Refund
from app.products.models import Product
from app.purchasing.models import (
    PurchaseEvent,
    PurchaseLine,
    PurchaseOrder,
    PurchaseReceipt,
    Supplier,
    SupplyTerm,
)
from app.stock.models import StockMovement
from app.supplier_messages.models import SupplierMessage

__all__ = [
    "Notification",
    "Order",
    "OrderItem",
    "OrderReturn",
    "OrderReturnItem",
    "OutboxTask",
    "Product",
    "PurchaseEvent",
    "PurchaseLine",
    "PurchaseOrder",
    "PurchaseReceipt",
    "Refund",
    "StockMovement",
    "Supplier",
    "SupplierMessage",
    "SupplyTerm",
]
