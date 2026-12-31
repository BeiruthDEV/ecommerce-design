"""Encontrado pelo simulador de caos: a queda do banco virava erro 500."""

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError, TimeoutError

from app.database import get_db
from app.main import app


def test_conexoes_mortas_sao_trocadas_quando_o_banco_volta(loja, cliente, engine):
    loja.criar_produto(estoque=1)
    assert engine.pool.checkedin() > 0, "sem conexão guardada, o teste não provaria nada"

    # Por fora do pool, encerra as conexões dele, como faz um reinício do banco.
    with psycopg.connect(engine.url.render_as_string(False).replace("+psycopg", "")) as db:
        db.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname = current_database() AND pid <> pg_backend_pid()"
        )

    assert cliente.get("/products").status_code == 200


@pytest.mark.parametrize(
    "erro", [OperationalError("SELECT 1", {}, Exception("sem conexao")), TimeoutError()]
)
def test_banco_fora_do_ar_responde_503(cliente, erro):
    def sem_banco():
        raise erro

    app.dependency_overrides[get_db] = sem_banco
    try:
        resposta = TestClient(app, raise_server_exceptions=False).get("/products")
    finally:
        app.dependency_overrides.clear()

    assert resposta.status_code == 503
    assert resposta.headers["Retry-After"] == "1"
