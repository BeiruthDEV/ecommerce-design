"""Transições de status, devolução ao cancelar e acesso administrativo."""

import pytest

from tests.test_estoque import em_paralelo


def test_cancelar_pedido_pago_devolve_estoque_e_marca_estorno(loja, comprar, mudar_status):
    """N3: cancelar pela rota não devolvia estoque nem registrava o estorno devido."""
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1))

    pedido = mudar_status(1, "Cancelado").json()

    assert (pedido["status"], pedido["payment_status"]) == ("Cancelado", "estorno_pendente")
    assert loja.estoque(produto) == 1


def test_cancelamentos_simultaneos_devolvem_uma_vez(loja, comprar, mudar_status, disputa):
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1))

    with disputa(participantes=2, tabela="orders") as estado:
        respostas = em_paralelo(*[lambda: mudar_status(1, "Cancelado")] * 2)

    assert len(estado.chegaram) == 2
    assert sorted(r.status_code for r in respostas) == [200, 409]
    assert loja.estoque(produto) == 1


def test_enviar_e_cancelar_simultaneos_so_um_vence(loja, comprar, mudar_status, disputa):
    """N4: o pedido terminava Enviado com pagamento cancelado."""
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1))

    with disputa(participantes=2, tabela="orders") as estado:
        respostas = em_paralelo(
            lambda: mudar_status(1, "Enviado"), lambda: mudar_status(1, "Cancelado")
        )

    assert len(estado.chegaram) == 2
    assert sorted(r.status_code for r in respostas) == [200, 409]
    pedido = loja.pedidos()[0]
    assert (pedido.status, pedido.payment_status, loja.estoque(produto)) in [
        ("Enviado", "aprovado", 0),
        ("Cancelado", "estorno_pendente", 1),
    ]


def test_caminho_completo_ate_a_entrega(loja, comprar, mudar_status):
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1))

    assert mudar_status(1, "Enviado").status_code == 200
    assert mudar_status(1, "Entregue").status_code == 200
    assert loja.pedidos()[0].payment_status == "aprovado"


def test_recusa_do_pagamento_fica_registrada(loja, comprar):
    """N9: `recusado` era sobrescrito por `cancelado`."""
    produto = loja.criar_produto(estoque=1, preco="20000.00")

    pedido = comprar((produto, 1)).json()

    assert (pedido["status"], pedido["payment_status"]) == ("Cancelado", "recusado")


@pytest.mark.parametrize("rota", ["/orders", "/orders/1", "/notifications"])
@pytest.mark.parametrize("cabecalho", [{}, {"Authorization": "Bearer errado"}])
def test_dados_de_clientes_exigem_administrador(loja, cliente, rota, cabecalho):
    """N5: nome, e-mail e endereço de todos os clientes eram públicos."""
    loja.criar_pedido(status="Pendente", payment_status="pendente")

    assert cliente.get(rota, headers=cabecalho).status_code == 401


@pytest.mark.parametrize("rota", ["/orders", "/orders/1", "/notifications"])
def test_administrador_tem_acesso(loja, cliente, admin, rota):
    loja.criar_pedido(status="Pendente", payment_status="pendente")

    assert cliente.get(rota, headers=admin).status_code == 200
