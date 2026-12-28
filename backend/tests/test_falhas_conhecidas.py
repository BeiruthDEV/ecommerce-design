"""Reproduz as falhas de docs/diagnostico.md.

Cada teste descreve o comportamento CORRETO e, por isso, falha até a correção.
Os marcados com falha_aberta rodam num job separado do CI, que mostra a falha sem
bloquear. Ao corrigir, remova só a marca. Não usar skip/xfail nem afrouxar asserções.
"""

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest


@pytest.mark.falha_aberta
def test_falha_1_ultima_unidade_so_pode_ser_vendida_uma_vez(loja, comprar, disputa):
    produto = loja.criar_produto(estoque=1)

    with disputa(participantes=2) as estado, ThreadPoolExecutor(2) as compradores:
        futuros = [compradores.submit(comprar, (produto, 1)) for _ in range(2)]
        codigos = sorted(f.result(timeout=30).status_code for f in futuros)

    assert len(estado.chegaram) == 2, "a disputa não aconteceu; o teste não provaria nada"
    # Conferir só o estoque não basta: ele termina em 0 mesmo com duas vendas.
    assert loja.unidades_vendidas(produto) == 1
    assert loja.estoque(produto) == 0
    assert codigos[0] == 201 and 400 <= codigos[1] < 500


@pytest.mark.falha_aberta
def test_falha_2_item_repetido_no_carrinho_respeita_o_estoque(loja, comprar):
    produto = loja.criar_produto(estoque=1)

    resposta = comprar((produto, 1), (produto, 1))

    assert loja.estoque(produto) == 1
    assert loja.unidades_vendidas(produto) == 0
    assert 400 <= resposta.status_code < 500


@pytest.mark.falha_aberta
def test_falha_3_pagamento_recusado_devolve_o_estoque(loja, comprar):
    # O cartão simulado recusa totais acima de R$ 12.000.
    produto = loja.criar_produto(estoque=1, preco="20000.00")

    comprar((produto, 1), pagamento="cartao")

    assert [p.status for p in loja.pedidos()] == ["Cancelado"]
    assert loja.estoque(produto) == 1


@pytest.mark.falha_aberta
def test_falha_4a_anonimo_nao_altera_status_do_pedido(loja, cliente):
    pedido = loja.criar_pedido(status="Pendente", payment_status="pendente")

    resposta = cliente.patch(f"/orders/{pedido}/status", json={"status": "Pago"})

    assert resposta.status_code == 401
    assert loja.pedidos()[0].status == "Pendente"


@pytest.mark.falha_aberta
@pytest.mark.parametrize(
    ("origem", "pagamento", "destino"),
    [
        ("Cancelado", "cancelado", "Pago"),
        ("Entregue", "aprovado", "Pendente"),
        ("Pendente", "pendente", "Entregue"),
    ],
)
def test_falha_4b_transicao_invalida_e_recusada(loja, cliente, origem, pagamento, destino):
    pedido = loja.criar_pedido(status=origem, payment_status=pagamento)

    resposta = cliente.patch(f"/orders/{pedido}/status", json={"status": destino})

    # Exige 409, e não "qualquer 4xx": quando a rota pedir autenticação, um 401 faria
    # este teste passar sem que a transição tivesse sido avaliada.
    assert resposta.status_code == 409
    assert loja.pedidos()[0].status == origem


@pytest.mark.falha_aberta
@pytest.mark.parametrize("pagamento", ["pix", "boleto"])
def test_falha_5_pagamento_pendente_nao_segura_estoque_para_sempre(loja, comprar, pagamento):
    produto = loja.criar_produto(estoque=1)
    assert comprar((produto, 1), pagamento=pagamento).status_code == 201
    assert loja.pedidos()[0].payment_status == "pendente"

    loja.envelhecer_pedidos(dias=30)

    assert comprar((produto, 1)).status_code == 201


@pytest.mark.parametrize("pagamento", ["pix", "boleto"])
def test_falha_6_cobranca_nao_perde_centavo(loja, comprar, pagamento):
    # 529,90 + 39,90 de frete = 569,80. Em float, 569.8 * 100 = 56979.99..., e int() trunca.
    produto = loja.criar_produto(estoque=1, preco="529.90")

    cobranca = comprar((produto, 1), pagamento=pagamento).json()["payment_details"]

    assert "56980" in cobranca


def test_falha_6_total_fecha_com_as_parcelas(loja, comprar):
    # Desconto de 5% sobre 5.000,10 é 250,005. Arredondar desconto e total em separado
    # dava 250,01 e 4.750,10: um centavo a mais do que as parcelas mostradas ao cliente.
    produto = loja.criar_produto(estoque=1, preco="5000.10")

    pedido = comprar((produto, 1), pagamento="pix").json()

    subtotal, frete, desconto, total = (
        Decimal(str(pedido[campo])) for campo in ("subtotal", "shipping", "discount", "total")
    )
    assert (subtotal, desconto) == (Decimal("5000.10"), Decimal("250.01"))
    assert total == subtotal + frete - desconto
