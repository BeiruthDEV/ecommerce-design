"""Compras de fornecedores: recebimento, atraso, entrega parcial e desistência."""

from datetime import timedelta

import pytest

from app.purchasing.service import today
from tests.test_estoque import em_paralelo


def daqui_a(dias: int) -> str:
    return (today() + timedelta(days=dias)).isoformat()


@pytest.fixture
def pedir(deposito):
    """Cria o fornecedor e um pedido de compra com entregas em (produto, quantidade, dias)."""

    def _pedir(*linhas) -> int:
        fornecedor = deposito("POST", "/suppliers", name="Fornecedor").json()["id"]
        resposta = deposito(
            "POST",
            "/purchase-orders",
            supplier_id=fornecedor,
            lines=[
                {"product_id": p, "quantity": q, "unit_cost": 10, "expected_on": daqui_a(d)}
                for p, q, d in linhas
            ],
        )
        assert resposta.status_code == 201
        return resposta.json()["id"]

    return _pedir


@pytest.fixture
def receber(deposito):
    def _receber(compra: int, *itens, nota="NF-1"):
        return deposito(
            "POST",
            f"/purchase-orders/{compra}/receipts",
            document=nota,
            items=[{"product_id": p, "quantity": q} for p, q in itens],
        )

    return _receber


@pytest.fixture
def remarcar(deposito):
    def _remarcar(compra: int, produto: int, *entregas, **opcoes):
        return deposito(
            "PUT",
            f"/purchase-orders/{compra}/schedule",
            product_id=produto,
            deliveries=[{"quantity": q, "expected_on": daqui_a(d)} for q, d in entregas],
            reason="Combinado por telefone",
            **opcoes,
        )

    return _remarcar


def linhas(resposta) -> list[tuple[int, int, str]]:
    return [(i["quantity"], i["received"], i["expected_on"]) for i in resposta.json()["lines"]]


def test_pedido_de_compra_nao_vira_estoque_antes_de_chegar(loja, pedir, comprar):
    """F1"""
    produto = loja.criar_produto(estoque=0)
    pedir((produto, 10, 5))

    assert loja.estoque(produto) == 0
    assert comprar((produto, 1)).status_code == 400


def test_entrega_parcial_entra_e_o_resto_continua_esperado(loja, pedir, receber):
    """F2"""
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))

    parcial = receber(compra, (produto, 4))
    assert parcial.json()["status"] == "Aberta"
    assert linhas(parcial) == [(10, 4, daqui_a(5))]
    assert loja.estoque(produto) == 4

    assert receber(compra, (produto, 6), nota="NF-2").json()["status"] == "Recebida"
    assert loja.movimentos(produto) == [("compra", 4), ("compra", 6)]


def test_mesma_nota_da_entrada_uma_vez(loja, pedir, receber, disputa):
    """F3"""
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))

    with disputa(participantes=2, tabela="purchase_orders") as estado:
        respostas = em_paralelo(*[lambda: receber(compra, (produto, 5))] * 2)

    assert len(estado.chegaram) == 2
    assert sorted(r.status_code for r in respostas) == [200, 201]
    assert loja.estoque(produto) == 5
    assert receber(compra, (produto, 4)).status_code == 409


def test_nao_recebe_mais_do_que_pediu(loja, pedir, receber, disputa):
    """F4: nem com duas notas diferentes chegando juntas."""
    a, b = loja.criar_produto(estoque=0), loja.criar_produto(estoque=0)
    compra = pedir((a, 10, 5), (b, 10, 5))
    assert receber(compra, (a, 1), (b, 11), nota="NF-0").status_code == 409
    assert loja.estoque(a) == 0

    with disputa(participantes=2, tabela="purchase_orders"):
        respostas = em_paralelo(
            lambda: receber(compra, (a, 6), nota="NF-1"),
            lambda: receber(compra, (a, 6), nota="NF-2"),
        )

    assert sorted(r.status_code for r in respostas) == [201, 409]
    assert loja.estoque(a) == 6


def test_atraso_aparece_ate_ser_remarcado(loja, pedir, deposito, remarcar):
    """F5: no próprio dia ainda não está atrasado."""
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))

    def atrasados():
        return [c["id"] for c in deposito("GET", "/purchase-orders?late=true").json()]

    loja.avancar_tempo(days=5)
    assert atrasados() == []
    loja.avancar_tempo(days=1)
    assert atrasados() == [compra]
    remarcar(compra, produto, (10, 3))
    assert atrasados() == []


def test_entrega_dividida_em_duas_datas(loja, pedir, receber, remarcar):
    """F6: o que já chegou não muda; o recebimento abate da data mais próxima."""
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))
    receber(compra, (produto, 2))

    dividida = remarcar(compra, produto, (4, 9), (4, 2))
    assert linhas(dividida) == [
        (4, 0, daqui_a(2)),
        (2, 2, daqui_a(5)),
        (4, 0, daqui_a(9)),
    ]

    depois = receber(compra, (produto, 5), nota="NF-2")
    assert [(q, r) for q, r, _ in linhas(depois)] == [(4, 4), (2, 2), (4, 1)]


def test_so_metade_exige_dizer_o_destino_do_resto(loja, pedir, remarcar):
    """F7: o sistema não adivinha se o que faltou vem depois ou nunca."""
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))

    assert remarcar(compra, produto, (5, 5)).status_code == 409
    assert remarcar(compra, produto, (11, 5)).status_code == 409

    aceito = remarcar(compra, produto, (5, 5), cancel_remaining=True)
    assert linhas(aceito) == [(5, 0, daqui_a(5))]
    assert "5 cancelada(s)" in aceito.json()["events"][-1]["description"]


def test_fornecedor_desiste(loja, pedir, receber, remarcar):
    """F8: encerrado não recebe mais nada."""
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))
    receber(compra, (produto, 3))

    encerrada = remarcar(compra, produto, cancel_remaining=True)

    assert encerrada.json()["status"] == "Encerrada"
    assert linhas(encerrada) == [(3, 3, daqui_a(5))]
    assert receber(compra, (produto, 1), nota="NF-2").status_code == 409


def test_data_no_passado_e_recusada(loja, pedir, remarcar):
    produto = loja.criar_produto(estoque=0)
    compra = pedir((produto, 10, 5))

    assert remarcar(compra, produto, (10, -1)).status_code == 422


@pytest.mark.parametrize(
    "metodo, rota",
    [
        ("POST", "/products/1/counts"),
        ("POST", "/orders/1/restock"),
        ("POST", "/orders/1/returns"),
        ("GET", "/suppliers"),
        ("POST", "/suppliers"),
        ("GET", "/purchase-orders"),
        ("POST", "/purchase-orders"),
        ("GET", "/purchase-orders/1"),
        ("POST", "/purchase-orders/1/receipts"),
        ("PUT", "/purchase-orders/1/schedule"),
    ],
)
def test_rotas_do_deposito_exigem_administrador(cliente, metodo, rota):
    assert cliente.request(metodo, rota, json={}).status_code == 401
