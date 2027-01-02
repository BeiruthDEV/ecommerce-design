"""A demonstração publicada: um processo só sobe API, worker e gateway."""

import os
import subprocess
import sys
import time

import httpx
import pytest

from app.config import database_url, origins
from demo.restock import restock
from tests.conftest import BACKEND
from tests.gateway import porta_livre


@pytest.mark.parametrize("prefixo", ["postgres://", "postgresql://", "postgresql+psycopg://"])
def test_aceita_o_endereco_que_o_provedor_do_banco_entrega(prefixo):
    endereco = database_url(f"{prefixo}u:s@host/banco?sslmode=require")

    assert endereco == "postgresql+psycopg://u:s@host/banco?sslmode=require"


def test_origens_da_loja_vem_do_ambiente():
    assert origins("https://loja.example.com/, http://localhost:5173") == [
        "https://loja.example.com",
        "http://localhost:5173",
    ]
    assert origins("") == ["http://localhost:5173", "http://127.0.0.1:5173"]


def test_reposicao_so_completa_o_que_esta_acabando_e_entra_no_livro(loja):
    acabando, cheio = loja.criar_produto(estoque=1), loja.criar_produto(estoque=30)

    restock()

    assert (loja.estoque(acabando), loja.estoque(cheio)) == (20, 30)
    assert loja.movimentos(acabando)[-1] == ("ajuste", 19)


def test_um_comando_sobe_a_demonstracao_e_cobra_um_pedido(sessoes):
    porta = porta_livre()
    ambiente = os.environ | {"PORT": str(porta), "GATEWAY_PORT": str(porta_livre())}
    processo = subprocess.Popen([sys.executable, "-m", "demo.start"], cwd=BACKEND, env=ambiente)
    api = f"http://127.0.0.1:{porta}"
    try:
        for _ in range(100):
            try:
                produtos = httpx.get(f"{api}/products").json()
                if produtos:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.1)
        pedido = httpx.post(
            f"{api}/checkout",
            json={
                "customer_name": "Ana Teste",
                "customer_email": "ana@example.com",
                "address": "Rua A, 10",
                "payment_method": "cartao",
                "items": [{"product_id": produtos[0]["id"], "quantity": 1}],
            },
        )
        assert pedido.json()["payment_status"] == "aprovado"
    finally:
        processo.terminate()
        # Encerrar precisa levar junto os três filhos, sem ficar pendurado.
        assert processo.wait(timeout=15) == 0
    with pytest.raises(httpx.ConnectError):
        httpx.get(api)
