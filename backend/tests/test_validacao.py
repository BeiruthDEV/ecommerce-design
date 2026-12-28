"""Entradas inválidas devem virar erro do cliente (422), nunca 500 ou um pedido ruim."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

ACIMA_DO_LIMITE = 2**31  # INTEGER do PostgreSQL vai até 2**31 - 1


@pytest.fixture
def cliente_sem_excecao(cliente):
    """Devolve o 500 como resposta, em vez de propagar a exceção para o teste."""
    return TestClient(app, raise_server_exceptions=False)


def _pedido(**campos):
    return {
        "customer_name": "Ana Teste",
        "customer_email": "ana@example.com",
        "address": "Rua A, 10",
        "payment_method": "pix",
        "items": [{"product_id": 1, "quantity": 1}],
    } | campos


@pytest.mark.parametrize("rota", ["/products", "/orders"])
@pytest.mark.parametrize("identificador", [ACIMA_DO_LIMITE, -ACIMA_DO_LIMITE - 1])
def test_n11_id_fora_do_limite_na_rota(cliente_sem_excecao, admin, rota, identificador):
    resposta = cliente_sem_excecao.get(f"{rota}/{identificador}", headers=admin)

    assert resposta.status_code == 422


def test_n11_id_fora_do_limite_no_status(cliente_sem_excecao, admin):
    resposta = cliente_sem_excecao.patch(
        f"/orders/{ACIMA_DO_LIMITE}/status", json={"status": "Pago"}, headers=admin
    )

    assert resposta.status_code == 422


def test_n11_id_fora_do_limite_no_carrinho(cliente_sem_excecao):
    itens = [{"product_id": ACIMA_DO_LIMITE, "quantity": 1}]

    assert cliente_sem_excecao.post("/checkout", json=_pedido(items=itens)).status_code == 422


@pytest.mark.parametrize("campo", ["customer_name", "address"])
def test_n12_texto_so_com_espacos_e_recusado(loja, cliente, campo):
    loja.criar_produto(estoque=1)

    resposta = cliente.post("/checkout", json=_pedido(**{campo: " " * 10}))

    assert resposta.status_code == 422
    assert loja.pedidos() == []


def test_n12_espacos_nas_pontas_sao_removidos(loja, cliente):
    loja.criar_produto(estoque=1)

    resposta = cliente.post("/checkout", json=_pedido(customer_name="  Ana Teste  "))

    assert resposta.json()["customer_name"] == "Ana Teste"


# O SQLite ignorava o tamanho das colunas e aceitava NUL; o PostgreSQL recusa os dois.
@pytest.mark.parametrize(
    "campos",
    [
        {"payment_method": "x" * 41},
        {"customer_email": "a@" + "b" * 60 + "." + "c" * 60 + "." + "d" * 60 + ".com"},
        {"customer_name": "Ana\x00Teste"},
        {"address": "Rua A\x00, 10"},
        {"payment_method": "pix\x00"},
    ],
    ids=["metodo_longo", "email_longo", "nome_nul", "endereco_nul", "metodo_nul"],
)
def test_texto_que_o_postgres_recusa(loja, cliente_sem_excecao, campos):
    loja.criar_produto(estoque=1)

    assert cliente_sem_excecao.post("/checkout", json=_pedido(**campos)).status_code == 422
