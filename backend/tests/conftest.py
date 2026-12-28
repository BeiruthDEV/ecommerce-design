"""Infraestrutura dos testes: PostgreSQL real, banco limpo a cada teste."""

import os
import re
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select, text, update
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

# O app cria uma engine ao ser importado e passa check_same_thread, opção que só
# existe no SQLite: apontá-lo para o PostgreSQL derruba o import. Até a Fase 1
# corrigir isso, a engine dele fica num SQLite em memória que nenhum teste usa, e
# as rotas recebem a sessão do PostgreSQL por dependency_overrides.
os.environ["DATABASE_URL"] = "sqlite://"

from app.config.database_singleton import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Order, OrderItem, Product  # noqa: E402

ESPERA_DA_BARREIRA = 2.0


def _url_de_teste():
    bruta = os.getenv("TEST_DATABASE_URL")
    if not bruta:
        # Falhar, e não pular: uma suíte pulada parece verde sem ter provado nada.
        raise pytest.UsageError(
            "Defina TEST_DATABASE_URL com um PostgreSQL de teste, por exemplo "
            "postgresql+psycopg://ecommerce:ecommerce@localhost:5433/ecommerce_test"
        )
    url = make_url(bruta)
    if url.get_backend_name() != "postgresql":
        raise pytest.UsageError("Os testes exigem PostgreSQL; SQLite não reproduz a disputa.")
    if not (url.database or "").endswith("_test"):
        # A suíte apaga todas as tabelas: o sufixo evita apontá-la para um banco real.
        raise pytest.UsageError("O nome do banco de TEST_DATABASE_URL precisa terminar em _test.")
    return url


def pytest_configure(config):
    _url_de_teste()


@pytest.fixture(scope="session")
def engine():
    engine = create_engine(_url_de_teste(), pool_size=10)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def sessoes(engine):
    tabelas = ", ".join(tabela.name for tabela in Base.metadata.sorted_tables)
    with engine.begin() as conexao:
        conexao.execute(text(f"TRUNCATE {tabelas} RESTART IDENTITY CASCADE"))
    return sessionmaker(bind=engine, autoflush=False)


@pytest.fixture
def cliente(sessoes):
    def sessao_postgres():
        with sessoes() as db:
            yield db

    app.dependency_overrides[get_db] = sessao_postgres
    yield TestClient(app)
    app.dependency_overrides.clear()


class Loja:
    """Prepara cenários e lê o banco direto, sem depender das rotas testadas."""

    def __init__(self, sessoes):
        self.sessoes = sessoes

    def criar_produto(self, estoque: int, preco: str = "100.00") -> int:
        with self.sessoes.begin() as db:
            produto = Product(
                name="Produto de teste", description="-", price=Decimal(preco), stock=estoque
            )
            db.add(produto)
            db.flush()
            return produto.id

    def criar_pedido(self, status: str, payment_status: str) -> int:
        with self.sessoes.begin() as db:
            pedido = Order(
                customer_name="Ana Teste",
                customer_email="ana@example.com",
                address="Rua A, 10",
                payment_method="pix",
                payment_status=payment_status,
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

    def envelhecer_pedidos(self, dias: int) -> None:
        """Simula a passagem do tempo recuando a criação dos pedidos."""
        with self.sessoes.begin() as db:
            db.execute(update(Order).values(created_at=datetime.utcnow() - timedelta(days=dias)))


@pytest.fixture
def loja(sessoes):
    return Loja(sessoes)


@pytest.fixture
def comprar(cliente):
    def _comprar(*itens: tuple[int, int], pagamento: str = "cartao"):
        # Um TestClient por chamada: cada compra pode vir de uma thread diferente.
        return TestClient(app).post(
            "/checkout",
            json={
                "customer_name": "Ana Teste",
                "customer_email": "ana@example.com",
                "address": "Rua A, 10",
                "payment_method": pagamento,
                "items": [{"product_id": p, "quantity": q} for p, q in itens],
            },
        )

    return _comprar


class Disputa:
    def __init__(self, participantes: int):
        self.barreira = threading.Barrier(participantes)
        self.chegaram: set[int] = set()


@pytest.fixture
def disputa(engine):
    """Segura cada comprador logo após seu primeiro comando SQL sobre `products`.

    Ninguém segue até que todos tenham lido o mesmo estoque, o que torna a corrida
    determinística. A barreira observa o SQL, e não um método do app, para
    sobreviver à refatoração. Se a correção usar trava no banco, o segundo comprador
    fica preso no PostgreSQL e nunca chega: a espera expira e o primeiro continua.
    """

    @contextmanager
    def _disputa(participantes: int):
        estado = Disputa(participantes)

        def segurar(conn, cursor, statement, parameters, context, executemany):
            thread = threading.get_ident()
            if thread in estado.chegaram or not re.search(r"\bproducts\b", statement):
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
