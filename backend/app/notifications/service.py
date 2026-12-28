from sqlalchemy.orm import Session

from app.notifications.models import Notification
from app.orders.service import get_order


def deliver_status_change(db: Session, order_id: int, change: str) -> None:
    """Envia os avisos simulados. `change` descreve a mudança: "Pendente para Pago"."""
    order = get_order(db, order_id)
    db.add_all(
        [
            Notification(
                order_id=order.id,
                channel="email",
                message=(
                    f"E-mail simulado para {order.customer_email}: "
                    f"pedido #{order.id} mudou de {change}."
                ),
            ),
            Notification(
                order_id=order.id,
                channel="dashboard",
                message=f"Painel: pedido #{order.id} mudou de {change}.",
            ),
        ]
    )
