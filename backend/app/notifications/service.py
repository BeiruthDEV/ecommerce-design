from sqlalchemy.orm import Session

from app.notifications.models import Notification
from app.orders.models import Order


def notify_status_change(db: Session, order: Order, old_status: str) -> None:
    """Grava os avisos na transação de quem chama: só existem se a mudança existir."""
    db.add_all(
        [
            Notification(
                order_id=order.id,
                channel="email",
                message=(
                    f"E-mail simulado para {order.customer_email}: "
                    f"pedido #{order.id} mudou de {old_status} para {order.status}."
                ),
            ),
            Notification(
                order_id=order.id,
                channel="dashboard",
                message=f"Painel: pedido #{order.id} agora esta com status {order.status}.",
            ),
        ]
    )
