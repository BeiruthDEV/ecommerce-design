"""Fila de tarefas dentro do próprio PostgreSQL.

`enqueue` participa da transação de quem chama: a tarefa existe se, e só se, a mudança
que a motivou existir. A execução é "ao menos uma vez": se o processo cair no meio, a
tarefa volta. Por isso toda tarefa precisa poder ser repetida sem efeito dobrado.
"""

from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.outbox.models import OutboxTask, TaskKind

# Tempo que um worker tem para concluir. Precisa superar as chamadas ao gateway somadas;
# se o worker morrer, outro assume a tarefa depois disso.
LEASE = timedelta(seconds=30)
MAX_BACKOFF_SECONDS = 300


def enqueue(
    db: Session,
    kind: TaskKind,
    order_id: int,
    message: str | None = None,
    delay: timedelta = timedelta(0),
) -> OutboxTask:
    task = OutboxTask(
        kind=kind, order_id=order_id, message=message, available_at=func.now() + delay
    )
    db.add(task)
    return task


def claim(db: Session) -> OutboxTask | None:
    """Pega a próxima tarefa vencida e a esconde dos outros workers até o fim do prazo."""
    next_id = (
        select(OutboxTask.id)
        .where(OutboxTask.done_at.is_(None), OutboxTask.available_at <= func.now())
        .order_by(OutboxTask.available_at, OutboxTask.id)
        .limit(1)
        # Quem encontra a linha travada pula para a próxima em vez de esperar.
        .with_for_update(skip_locked=True)
        .scalar_subquery()
    )
    task = db.scalar(
        update(OutboxTask)
        .where(OutboxTask.id == next_id)
        .values(attempts=OutboxTask.attempts + 1, available_at=func.now() + LEASE)
        .returning(OutboxTask)
    )
    db.commit()
    return task


def complete(db: Session, task_id: int) -> None:
    """Marca como feita na mesma transação que grava o resultado."""
    db.execute(update(OutboxTask).where(OutboxTask.id == task_id).values(done_at=func.now()))


def reschedule(db: Session, task_id: int, attempts: int, error: str) -> None:
    """Nova tentativa com espera crescente. Nunca desiste: pode haver dinheiro envolvido."""
    delay = timedelta(seconds=min(2 ** min(attempts, 10), MAX_BACKOFF_SECONDS))
    db.execute(
        update(OutboxTask)
        .where(OutboxTask.id == task_id)
        .values(available_at=func.now() + delay, last_error=error[:500])
    )
    db.commit()
