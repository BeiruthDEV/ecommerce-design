"""Quando a prateleira não concorda com o sistema: contagem, separação e devolução.

Cada teste cita a regra de docs/regras.md que ele prova.
"""

import pytest

from tests.test_estoque import em_paralelo


@pytest.fixture
def contar(deposito):
    def _contar(produto: int, quantidade: int):
        return deposito(
            "POST", f"/products/{produto}/counts", counted=quantidade, reason="Inventario"
        )

    return _contar


@pytest.fixture
def entregue(comprar, mudar_status):
    """Compra e leva o pedido até a entrega."""

    def _entregue(*itens, **opcoes) -> dict:
        pedido = comprar(*itens, **opcoes).json()
        mudar_status(pedido["id"], "Enviado")
        assert mudar_status(pedido["id"], "Entregue").status_code == 200
        return pedido

    return _entregue


@pytest.fixture
def devolver(deposito):
    def _devolver(pedido: int, *itens, protocolo="D-1", motivo="arrependimento"):
        return deposito(
            "POST",
            f"/orders/{pedido}/returns",
            protocol=protocolo,
            reason=motivo,
            items=[{"product_id": p, "quantity": q, "damaged": a} for p, q, a in itens],
        )

    return _devolver


# Contagem


def test_contagem_igual_nao_mexe_no_livro(loja, comprar, contar):
    """C1: vendido e ainda no prédio conta como presente."""
    produto = loja.criar_produto(estoque=5)
    comprar((produto, 2))

    resposta = contar(produto, 5).json()

    assert (resposta["expected"], resposta["difference"]) == (5, 0)
    assert loja.movimentos(produto) == [("inicial", 5), ("venda", -2)]


@pytest.mark.parametrize("contado, saldo, ajuste", [(7, 5, 2), (3, 1, -2)])
def test_contagem_ajusta_a_diferenca(loja, comprar, contar, contado, saldo, ajuste):
    """C2: sobra e falta entram no livro como ajuste, sem mexer no pedido."""
    produto = loja.criar_produto(estoque=5)
    comprar((produto, 2))

    assert contar(produto, contado).json()["cancelled_orders"] == []

    assert loja.estoque(produto) == saldo
    assert loja.movimentos(produto)[-1] == ("ajuste", ajuste)
    assert loja.pedidos()[0].status == "Pago"


def test_enviado_nao_conta_como_presente(loja, comprar, contar, mudar_status):
    """C1: o que já saiu do prédio não é esperado na contagem."""
    produto = loja.criar_produto(estoque=5)
    comprar((produto, 2))
    mudar_status(1, "Enviado")

    assert contar(produto, 3).json()["difference"] == 0


def test_falta_cancela_primeiro_quem_nao_pagou(loja, comprar, contar):
    """C3: vendido e inexistente. Sai quem não pagou; depois, a compra mais recente."""
    produto = loja.criar_produto(estoque=4)
    for pagamento in ("cartao", "pix", "cartao", "cartao"):
        comprar((produto, 1), pagamento=pagamento)

    resposta = contar(produto, 2).json()

    assert resposta["cancelled_orders"] == [2, 4]
    assert [p.status for p in loja.pedidos()] == ["Pago", "Cancelado", "Pago", "Cancelado"]
    assert loja.estoque(produto) == 0


def test_falta_estorna_o_pago_e_devolve_os_outros_itens(loja, comprar, contar, gateway):
    """C3: o cancelamento é do pedido inteiro, com estorno total."""
    sumiu, outro = loja.criar_produto(estoque=1), loja.criar_produto(estoque=1)
    comprar((sumiu, 1), (outro, 1))

    contar(sumiu, 0)
    loja.rodar_worker()

    assert loja.pedidos()[0].payment_status == "estornado"
    assert gateway.cobranca()["refunded_cents"] == gateway.cobranca()["amount_cents"]
    assert (loja.estoque(sumiu), loja.estoque(outro)) == (0, 1)


def test_falta_em_pedido_em_separacao_exige_decisao(loja, comprar, contar, mudar_status):
    """C4: quem está separando sabe mais que o sistema; nada é cancelado sozinho."""
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1))
    mudar_status(1, "Em separacao")

    assert contar(produto, 0).status_code == 409

    assert loja.pedidos()[0].status == "Em separacao"
    assert loja.estoque(produto) == 0


def test_falta_poupa_a_separacao_e_cancela_outro_pedido(loja, comprar, contar, mudar_status):
    """C4: havendo outro pedido a cancelar, o que está em separação segue."""
    produto = loja.criar_produto(estoque=2)
    comprar((produto, 1))
    comprar((produto, 1))
    mudar_status(2, "Em separacao")

    assert contar(produto, 1).json()["cancelled_orders"] == [1]
    assert [p.status for p in loja.pedidos()] == ["Cancelado", "Em separacao"]


def test_venda_durante_a_contagem_nao_se_perde(loja, comprar, contar, disputa):
    """C5: grava a diferença, não o valor contado; a venda simultânea continua valendo."""
    produto = loja.criar_produto(estoque=10)

    with disputa(participantes=2) as estado:
        contagem, compra = em_paralelo(
            lambda: contar(produto, 8), lambda: comprar((produto, 1))
        )

    assert len(estado.chegaram) == 2
    assert (contagem.status_code, compra.status_code) == (200, 201)
    assert loja.estoque(produto) == 7


def test_venda_da_ultima_unidade_durante_a_contagem(loja, comprar, contar, disputa):
    """C5: a unidade que faltava acabou de ser vendida; a contagem recomeça e a cancela."""
    produto = loja.criar_produto(estoque=1)

    with disputa(participantes=2):
        contagem, compra = em_paralelo(
            lambda: contar(produto, 0), lambda: comprar((produto, 1))
        )

    assert contagem.status_code == 200
    assert loja.estoque(produto) == 0
    assert loja.unidades_vendidas(produto) == 0
    assert compra.status_code in (201, 400)


def test_contagens_de_produtos_do_mesmo_pedido_nao_travam(loja, comprar, contar, disputa):
    """Duas contagens cancelam pedidos com os mesmos produtos, sem deadlock."""
    a, b = loja.criar_produto(estoque=2), loja.criar_produto(estoque=2)
    comprar((a, 1), (b, 1))
    comprar((b, 1), (a, 1))

    with disputa(participantes=2):
        respostas = em_paralelo(lambda: contar(a, 1), lambda: contar(b, 1))

    assert {r.status_code for r in respostas} <= {200, 409}
    assert 200 in {r.status_code for r in respostas}


# Cancelamento durante a separação


def test_cancelar_na_separacao_nao_vende_o_que_esta_na_caixa(loja, comprar, mudar_status):
    """S1: o dinheiro volta na hora; o saldo, só quando o produto voltar à prateleira."""
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1))
    mudar_status(1, "Em separacao")

    pedido = mudar_status(1, "Cancelado").json()

    assert (pedido["payment_status"], pedido["restock_pending"]) == ("estorno_pendente", True)
    assert loja.estoque(produto) == 0
    assert comprar((produto, 1)).status_code == 400


def test_recolocar_devolve_ao_saldo_e_separa_o_avariado(loja, comprar, mudar_status, deposito):
    """S2: a avaria entra no livro como perda, em vez de sumir."""
    produto = loja.criar_produto(estoque=3)
    comprar((produto, 3))
    mudar_status(1, "Em separacao")
    mudar_status(1, "Cancelado")

    resposta = deposito(
        "POST", "/orders/1/restock", damaged=[{"product_id": produto, "quantity": 1}]
    )

    assert resposta.json()["restock_pending"] is False
    assert loja.estoque(produto) == 2
    assert loja.movimentos(produto)[-2:] == [("devolucao", 3), ("perda", -1)]


def test_recolocar_duas_vezes_devolve_uma(loja, comprar, mudar_status, deposito, disputa):
    """S3"""
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1))
    mudar_status(1, "Em separacao")
    mudar_status(1, "Cancelado")

    with disputa(participantes=2, tabela="orders") as estado:
        respostas = em_paralelo(*[lambda: deposito("POST", "/orders/1/restock")] * 2)

    assert len(estado.chegaram) == 2
    assert sorted(r.status_code for r in respostas) == [200, 409]
    assert loja.estoque(produto) == 1


def test_despachar_e_cancelar_ao_mesmo_tempo(loja, comprar, mudar_status, disputa):
    """S4: ou a caixa sai, ou o dinheiro volta; nunca os dois."""
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1))
    mudar_status(1, "Em separacao")

    with disputa(participantes=2, tabela="orders") as estado:
        respostas = em_paralelo(
            lambda: mudar_status(1, "Enviado"), lambda: mudar_status(1, "Cancelado")
        )

    assert len(estado.chegaram) == 2
    assert sorted(r.status_code for r in respostas) == [200, 409]
    pedido = loja.pedidos()[0]
    assert (pedido.status, pedido.payment_status) in [
        ("Enviado", "aprovado"),
        ("Cancelado", "estorno_pendente"),
    ]


def test_contagem_enxerga_a_caixa_a_recolocar(loja, comprar, mudar_status, contar):
    """C1 e S1: o item cancelado ainda está no prédio."""
    produto = loja.criar_produto(estoque=2)
    comprar((produto, 1))
    mudar_status(1, "Em separacao")
    mudar_status(1, "Cancelado")

    assert contar(produto, 2).json()["difference"] == 0


# Devolução


def test_devolucao_total_estorna_tudo_inclusive_o_frete(loja, entregue, devolver, gateway):
    """D1"""
    produto = loja.criar_produto(estoque=2)
    pedido = entregue((produto, 2))
    assert pedido["shipping"] > 0

    assert devolver(1, (produto, 2, 0)).json()["refund_amount"] == pedido["total"]
    loja.rodar_worker()

    final = loja.pedidos()[0]
    assert (final.status, final.payment_status) == ("Devolvido", "estornado")
    assert gateway.cobranca()["refunded_cents"] == gateway.cobranca()["amount_cents"]
    assert loja.estoque(produto) == 2


def test_devolucao_parcial_estorna_so_os_itens(loja, entregue, devolver, gateway):
    """D2: o frete fica, e o pedido continua Entregue."""
    produto = loja.criar_produto(estoque=3, preco="100.00")
    entregue((produto, 3))

    assert devolver(1, (produto, 1, 1)).json()["refund_amount"] == 100
    loja.rodar_worker()

    pedido = loja.pedidos()[0]
    assert (pedido.status, pedido.payment_status) == ("Entregue", "aprovado")
    assert (gateway.cobranca()["status"], gateway.cobranca()["refunded_cents"]) == (
        "aprovado",
        10000,
    )
    # A unidade devolvida veio avariada: entra e sai.
    assert loja.movimentos(produto)[-2:] == [("devolucao_cliente", 1), ("perda", -1)]
    assert loja.estoque(produto) == 0


def test_devolver_aos_poucos_soma_exatamente_o_total(loja, entregue, devolver, gateway):
    """D3: com 5% de desconto, cada unidade vale 1583,3365. O arredondamento não sobra."""
    produto = loja.criar_produto(estoque=7, preco="1666.67")
    pedido = entregue((produto, 7))
    assert pedido["discount"] > 0

    valores = [
        devolver(1, (produto, 1, 0), protocolo=f"D-{n}").json()["refund_amount"]
        for n in range(7)
    ]
    loja.rodar_worker()

    assert round(sum(valores), 2) == pedido["total"]
    assert loja.pedidos()[0].payment_status == "estornado"
    assert gateway.cobranca()["refunded_cents"] == gateway.cobranca()["amount_cents"]
    assert gateway.cobranca()["refunds"] == 7


def test_repetir_o_protocolo_nao_devolve_de_novo(loja, entregue, devolver, disputa):
    """D4"""
    produto = loja.criar_produto(estoque=2)
    entregue((produto, 2))

    with disputa(participantes=2, tabela="orders") as estado:
        respostas = em_paralelo(*[lambda: devolver(1, (produto, 1, 0))] * 2)

    assert len(estado.chegaram) == 2
    assert sorted(r.status_code for r in respostas) == [200, 201]
    assert respostas[0].json() == respostas[1].json()
    assert loja.estoque(produto) == 1
    assert devolver(1, (produto, 2, 0)).status_code == 409


def test_nao_devolve_mais_do_que_comprou(loja, entregue, devolver, disputa):
    """D5: vale também para duas devoluções diferentes ao mesmo tempo."""
    produto, mantido, alheio = (loja.criar_produto(estoque=5) for _ in range(3))
    # O item mantido deixa o pedido Entregue: quem recusa é o limite, e não o status.
    entregue((produto, 2), (mantido, 1))

    assert devolver(1, (produto, 3, 0)).status_code == 409
    assert devolver(1, (alheio, 1, 0)).status_code == 409
    with disputa(participantes=2, tabela="orders") as estado:
        respostas = em_paralelo(
            lambda: devolver(1, (produto, 2, 0), protocolo="A"),
            lambda: devolver(1, (produto, 1, 0), protocolo="B"),
        )

    assert len(estado.chegaram) == 2
    assert sorted(r.status_code for r in respostas) == [201, 409]
    assert loja.pedidos()[0].status == "Entregue"


@pytest.mark.parametrize(
    "motivo, dias, esperado",
    [
        ("arrependimento", 6, 201),
        ("arrependimento", 8, 409),
        ("defeito", 8, 201),
        ("defeito", 91, 409),
    ],
)
def test_prazo_conta_da_entrega(loja, entregue, devolver, motivo, dias, esperado):
    """D6"""
    produto = loja.criar_produto(estoque=1)
    entregue((produto, 1))
    loja.avancar_tempo(days=dias)

    assert devolver(1, (produto, 1, 0), motivo=motivo).status_code == esperado


@pytest.mark.parametrize("status", [None, "Em separacao", "Enviado"])
def test_so_devolve_o_que_foi_entregue(loja, comprar, mudar_status, devolver, status):
    """D7"""
    produto = loja.criar_produto(estoque=1)
    comprar((produto, 1))
    if status:
        mudar_status(1, status)

    assert devolver(1, (produto, 1, 0)).status_code == 409


def test_status_devolvido_nao_se_escolhe_a_mao(loja, entregue, mudar_status):
    """D7: pularia o estorno e a conferência dos produtos."""
    produto = loja.criar_produto(estoque=1)
    entregue((produto, 1))

    assert mudar_status(1, "Devolvido").status_code == 409


def test_estorno_parcial_repetido_devolve_uma_vez(loja, entregue, devolver, gateway):
    """D8: o gateway estorna mas a resposta se perde; a nova tentativa usa a mesma chave."""
    produto = loja.criar_produto(estoque=2)
    entregue((produto, 2))
    loja.rodar_worker()
    devolver(1, (produto, 1, 0))
    gateway.programar("perder_resposta")

    loja.rodar_worker()
    assert "estornar" in loja.tarefas_pendentes()
    loja.avancar_tempo(minutes=10)
    loja.rodar_worker()

    assert "estornar" not in loja.tarefas_pendentes()
    assert (gateway.cobranca()["refunds"], gateway.cobranca()["refunded_cents"]) == (1, 10000)
