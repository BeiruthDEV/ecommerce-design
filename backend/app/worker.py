"""Processo de fundo: executa a outbox e expira reservas. python -m app.worker

Vários workers podem rodar juntos: cada tarefa e cada reserva é travada por um só.
"""

import logging
import signal
import threading

from sqlalchemy import func, select

from app import models  # noqa: F401  (sem isto, faltam tabelas neste processo)
from app.config import WORKER_THREADS
from app.database import SessionLocal
from app.notifications.service import deliver_status_change
from app.orders.models import Order, OrderStatus
from app.orders.service import transition
from app.outbox.models import TaskKind
from app.outbox.service import claim, complete, reschedule
from app.payments.service import check_charge, close_charge, refund_charge, request_charge

logger = logging.getLogger("worker")

HANDLERS = {
    TaskKind.CHARGE: lambda db, task: request_charge(db, task.order_id),
    TaskKind.CHECK: lambda db, task: check_charge(db, task.order_id),
    TaskKind.CLOSE: lambda db, task: close_charge(db, task.order_id),
    TaskKind.REFUND: lambda db, task: refund_charge(db, task.order_id),
    TaskKind.NOTIFY: lambda db, task: deliver_status_change(db, task.order_id, task.message),
}


def run_next_task() -> bool:
    """Executa uma tarefa. Devolve False se não havia nenhuma vencida."""
    with SessionLocal(expire_on_commit=False) as db:
        task = claim(db)
        if not task:
            return False
        db.expunge(task)
        try:
            HANDLERS[task.kind](db, task)
            complete(db, task.id)
            db.commit()
        except Exception as error:
            db.rollback()
            logger.warning("tarefa %s (%s) falhou: %r", task.id, task.kind, error)
            reschedule(db, task.id, task.attempts, repr(error))
        return True


def expire_next_reservation() -> bool:
    """Cancela um pedido vencido e devolve o estoque, sem depender do gateway."""
    with SessionLocal() as db:
        order = db.scalar(
            select(Order)
            .where(Order.status == OrderStatus.PENDING, Order.reserved_until <= func.now())
            .order_by(Order.reserved_until)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if not order:
            return False
        transition(db, order, OrderStatus.CANCELLED)
        db.commit()
        return True


def run_forever(stop: threading.Event) -> None:
    while not stop.is_set():
        try:
            worked = expire_next_reservation() | run_next_task()
        except Exception:
            # Banco fora do ar, por exemplo. O worker não pode morrer por isso.
            logger.exception("falha no worker; nova tentativa em 1s")
            worked = False
        if not worked:
            stop.wait(1)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    stop = threading.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stop.set())
    threads = [threading.Thread(target=run_forever, args=(stop,)) for _ in range(WORKER_THREADS)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()


if __name__ == "__main__":
    main()
