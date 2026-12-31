"""Infraestrutura dos testes: PostgreSQL real, banco limpo a cada teste."""

import os
import re
import threading
from contextlib import contextmanager
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from sqlalchemy import event, func, select, text, update
from sqlalchemy.engine import make_url

from tests.gateway import SEGREDO, GatewayDeTeste, assinar, evento, porta_livre

BACKEND = Path(__file__).resolve().parents[1]
ESPERA_DA_BARREIRA = 1.0


def _url_de_teste() -> str:
    # O app lê o mesmo .env; carregar aqui permite rodar só "python -m pytest".
    load_dotenv(BACKEND / ".env")
    bruta = os.getenv("TEST_DATABASE_URL")
    if not bruta:
        # Falhar, e não pular: uma suíte pulada parece verde sem ter provado nada.
        raise pytest.UsageError("Defina TEST_DATABASE_URL (veja backend/.env.example).")
    url = make_url(bruta)
    if url.get_backend_name() != "postgresql":
        raise pytest.UsageError("Os testes exigem PostgreSQL; SQLite não reproduz a disputa.")
    if not (url.database or "").endswith("_test"):
        # A suíte apaga todas as tabelas: o sufixo evita apontá-la para um banco real.
        raise pytest.UsageError("O nome do banco de TEST_DATABASE_URL precisa terminar em _test.")
    return bruta


# Precisa vir antes de importar o app, que cria a engine ao ser carregado.
os.environ["DATABASE_URL"] = _url_de_teste()
os.environ["ADMIN_TOKEN"] = TOKEN_DE_TESTE = "token-de-teste"
PORTA_DO_GATEWAY = porta_livre()
TIMEOUT_DO_GATEWAY = 0.3
os.environ |= {
    "GATEWAY_URL": f"http://127.0.0.1:{PORTA_DO_GATEWAY}",
    "GATEWAY_TIMEOUT": str(TIMEOUT_DO_GATEWAY),
    "WEBHOOK_SECRET": SEGREDO,
    "RESERVATION_SECONDS": "0",
}

from app.database import Base, SessionLocal  # noqa: E402
from app.database import engine as engine_do_app  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    Order,
    OrderItem,
    OutboxTask,
    Product,
    PurchaseLine,
    Refund,
    StockMovement,
)
from app.stock.service import MovementKind, record_movement  # noqa: E402
from app.worker import expire_next_reservation, run_next_task  # noqa: E402


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(BACKEND / "alembic.ini")


@pytest.fixture(scope="session")
def engine(alembic_config):
    """Banco montado pelas migrações, como em produção, e não por create_all."""
    with engine_do_app.begin() as conexao:
        conexao.execute(text("DROP SCHEMA public CASCADE"))
        conexao.execute(text("CREATE SCHEMA public"))
    command.upgrade(alembic_config, "head")
    yield engine_do_app
    engine_do_app.dispose()


@pytest.fixture(scope="session")
def gateway_no_ar():
    gateway = GatewayDeTeste(PORTA_DO_GATEWAY, TIMEOUT_DO_GATEWAY)
    gateway.iniciar()
    yield gateway
    gateway.parar()


@pytest.fixture
def gateway(gateway_no_ar) -> GatewayDeTeste:
    gateway_no_ar.limpar()
    gateway_no_ar.configurar()
    return gateway_no_ar


@pytest.fixture
def sessoes(engine, gateway):
    tabelas = ", ".join(tabela.name for tabela in Base.metadata.sorted_tables)
    with engine.begin() as conexao:
        conexao.execute(text(f"TRUNCATE {tabelas} RESTART IDENTITY CASCADE"))
    return SessionLocal


@pytest.fixture
def cliente(sessoes):
    return TestClient(app)


@pytest.fixture
def admin() -> dict[str, str]:
    return {"Authorization": f"Bearer {TOKEN_DE_TESTE}"}


class Loja:
    """Prepara cenários e lê o banco direto, sem depender das rotas testadas."""

    def __init__(self, sessoes):
        self.sessoes = sessoes

    def criar_produto(self, estoque: int, preco: str = "100.00") -> int:
        with self.sessoes.begin() as db:
            produto = Product(
                name="Produto de teste", description="-", price=Decimal(preco), stock=0
            )
            db.add(produto)
            db.flush()
            if estoque:
                record_movement(db, produto.id, estoque, MovementKind.INITIAL)
            return produto.id

    def criar_pedido(self, status: str, payment_status: str) -> int:
        with self.sessoes.begin() as db:
            pedido = Order(
                customer_name="Ana Teste",
                customer_email="ana@example.com",
                address="Rua A, 10",
                payment_method="pix",
                payment_status=payment_status,
                reserved_until=func.now() + timedelta(minutes=30),
                status=status,
                subtotal=Decimal("100.00"),
                shipping=Decimal("0.00"),
                discount=Decimal("0.00"),
                total=Decimal("100.00"),
            )
            db.add(pedido)
            db.flush()
            return pedido.id

    def estoque(self, produto_id: int) -> int:
        with self.sessoes() as db:
            return db.scalar(select(Product.stock).where(Product.id == produto_id))

    def movimentos(self, produto_id: int) -> list[tuple[str, int]]:
        with self.sessoes() as db:
            linhas = db.execute(
                select(StockMovement.kind, StockMovement.quantity)
                .where(StockMovement.product_id == produto_id)
                .order_by(StockMovement.id)
            )
            return [(str(tipo), quantidade) for tipo, quantidade in linhas]

    def itens_do_pedido(self, pedido_id: int) -> list[tuple[int, int, str]]:
        with self.sessoes() as db:
            itens = db.scalars(select(OrderItem).where(OrderItem.order_id == pedido_id))
            return [(i.product_id, i.quantity, str(i.unit_price)) for i in itens]

    def reajustar(self, produto_id: int, preco: str) -> None:
        with self.sessoes.begin() as db:
            db.get(Product, produto_id).price = Decimal(preco)

    def verificar_invariantes(self) -> None:
        with self.sessoes() as db:
            saldos = db.execute(
                select(Product.id, Product.stock, func.coalesce(func.sum(StockMovement.quantity), 0))
                .outerjoin(StockMovement)
                .group_by(Product.id)
            ).all()
            estornado_demais = db.scalars(
                select(Order.id)
                .join(Refund)
                .group_by(Order.id)
                .having(func.sum(Refund.amount) > Order.total)
            ).all()
        assert not estornado_demais, f"estorno acima do total: pedidos {estornado_demais}"
        for produto_id, saldo, soma in saldos:
            assert saldo >= 0, f"produto {produto_id} com estoque negativo: {saldo}"
            assert saldo == soma, f"produto {produto_id}: saldo {saldo}, livro {soma}"

    def unidades_vendidas(self, produto_id: int) -> int:
        with self.sessoes() as db:
            return db.scalar(
                select(func.coalesce(func.sum(OrderItem.quantity), 0))
                .join(Order)
                .where(OrderItem.product_id == produto_id, Order.status != "Cancelado")
            )

    def pedidos(self) -> list[Order]:
        with self.sessoes() as db:
            return list(db.scalars(select(Order).order_by(Order.id)))

    def avancar_tempo(self, **intervalo) -> None:
        """Simula a passagem do tempo recuando todos os horários gravados."""
        delta = timedelta(**intervalo)
        with self.sessoes.begin() as db:
            db.execute(
                update(Order).values(
                    created_at=Order.created_at - delta,
                    reserved_until=Order.reserved_until - delta,
                    delivered_at=Order.delivered_at - delta,
                )
            )
            db.execute(
                update(StockMovement).values(created_at=StockMovement.created_at - delta)
            )
            db.execute(
                update(PurchaseLine).values(expected_on=PurchaseLine.expected_on - delta)
            )
            db.execute(
                update(OutboxTask).values(available_at=OutboxTask.available_at - delta)
            )

    def envelhecer_pedidos(self, dias: int) -> None:
        """Passa o tempo com o worker no ar, como em produção."""
        self.avancar_tempo(days=dias)
        self.rodar_worker()

    def rodar_worker(self) -> None:
        """Executa tudo que já venceu e para, em vez de ficar em laço."""
        while expire_next_reservation() | run_next_task():
            pass

    def tarefas_pendentes(self) -> list[str]:
        with self.sessoes() as db:
            return list(
                db.scalars(
                    select(OutboxTask.kind)
                    .where(OutboxTask.done_at.is_(None))
                    .order_by(OutboxTask.id)
                )
            )


@pytest.fixture
def loja(sessoes):
    loja = Loja(sessoes)
    yield loja
    # Vale para todo teste, inclusive os que não tratam de estoque.
    loja.verificar_invariantes()


@pytest.fixture
def comprar(sessoes):
    def _comprar(*itens: tuple[int, int], pagamento: str = "cartao", chave: str | None = None, **campos):
        # Um TestClient por chamada: cada compra pode vir de uma thread diferente.
        return TestClient(app).post(
            "/checkout",
            headers={"Idempotency-Key": chave} if chave else {},
            json={
                "customer_name": "Ana Teste",
                "customer_email": "ana@example.com",
                "address": "Rua A, 10",
                "payment_method": pagamento,
                "items": [{"product_id": p, "quantity": q} for p, q in itens],
            }
            | campos,
        )

    return _comprar


@pytest.fixture
def mudar_status(sessoes, admin):
    def _mudar_status(pedido_id: int, status: str):
        return TestClient(app).patch(
            f"/orders/{pedido_id}/status", json={"status": status}, headers=admin
        )

    return _mudar_status


@pytest.fixture
def deposito(sessoes, admin):
    """Chama uma rota administrativa: deposito("POST", "/products/1/counts", counted=3)."""

    def _deposito(metodo: str, rota: str, **corpo):
        # Um TestClient por chamada, como em `comprar`.
        return TestClient(app).request(metodo, rota, json=corpo, headers=admin)

    return _deposito


@pytest.fixture
def webhook(sessoes):
    def _webhook(chave: str, status: str):
        corpo = evento(chave, status)
        return TestClient(app).post(
            "/webhooks/payments", content=corpo, headers=assinar(corpo)
        )

    return _webhook


class Disputa:
    def __init__(self, participantes: int):
        self.barreira = threading.Barrier(participantes)
        self.chegaram: set[int] = set()


@pytest.fixture
def disputa(engine):
    """Segura cada comprador logo após seu primeiro comando SQL sobre a tabela.

    Ninguém segue até que todos tenham lido o mesmo valor, o que torna a corrida
    determinística. A barreira observa o SQL, e não um método do app, para
    sobreviver à refatoração. Se a correção usar trava no banco, o segundo comprador
    fica preso no PostgreSQL e nunca chega: a espera expira e o primeiro continua.
    """

    @contextmanager
    def _disputa(participantes: int, tabela: str = "products"):
        estado = Disputa(participantes)

        def segurar(conn, cursor, statement, parameters, context, executemany):
            thread = threading.get_ident()
            if thread in estado.chegaram or not re.search(rf"\b{tabela}\b", statement):
                return
            estado.chegaram.add(thread)
            try:
                estado.barreira.wait(timeout=ESPERA_DA_BARREIRA)
            except threading.BrokenBarrierError:
                pass

        event.listen(engine, "after_cursor_execute", segurar)
        try:
            yield estado
        finally:
            event.remove(engine, "after_cursor_execute", segurar)

    return _disputa
