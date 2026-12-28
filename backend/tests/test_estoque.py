"""Estoque sob disputa e consistência entre saldo e livro de movimentações."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Product, StockMovement
from app.stock.service import MovementKind


def em_paralelo(*acoes):
    with ThreadPoolExecutor(len(acoes)) as executor:
        futuros = [executor.submit(acao) for acao in acoes]
        return [futuro.result(timeout=30) for futuro in futuros]


def test_vinte_compradores_cinco_unidades(loja, comprar, disputa):
    produto = loja.criar_produto(estoque=5)

    with disputa(participantes=20) as estado:
        respostas = em_paralelo(*[lambda: comprar((produto, 1))] * 20)

    assert len(estado.chegaram) == 20
    assert sorted(r.status_code for r in respostas) == [201] * 5 + [400] * 15
    assert loja.unidades_vendidas(produto) == 5
    assert loja.estoque(produto) == 0


def test_carrinhos_em_ordem_oposta_nao_travam(loja, comprar, disputa):
    """Cada comprador segura o primeiro produto antes de pedir o segundo.

    Se a baixa seguisse a ordem do carrinho, um esperaria pelo outro e o PostgreSQL
    derrubaria um deles por deadlock.
    """
    a, b = loja.criar_produto(estoque=5), loja.criar_produto(estoque=5)

    with disputa(participantes=2) as estado:
        respostas = em_paralelo(
            lambda: comprar((a, 1), (b, 1)), lambda: comprar((b, 1), (a, 1))
        )

    assert len(estado.chegaram) == 2
    assert [r.status_code for r in respostas] == [201, 201]
    assert (loja.estoque(a), loja.estoque(b)) == (3, 3)


def test_falta_de_um_item_nao_baixa_os_outros(loja, comprar):
    com_estoque, sem_estoque = loja.criar_produto(estoque=5), loja.criar_produto(estoque=0)

    assert comprar((com_estoque, 1), (sem_estoque, 1)).status_code == 400

    assert loja.estoque(com_estoque) == 5
    assert loja.pedidos() == []


def test_item_repetido_dentro_do_estoque_vira_uma_linha(loja, comprar):
    produto = loja.criar_produto(estoque=5)

    pedido = comprar((produto, 1), (produto, 2)).json()

    assert [(i["product_id"], i["quantity"]) for i in pedido["items"]] == [(produto, 3)]
    assert loja.estoque(produto) == 2


def test_forma_de_pagamento_invalida_nao_cria_pedido(loja, comprar):
    """N2: o pedido era gravado e o estoque baixado antes de validar o pagamento."""
    produto = loja.criar_produto(estoque=1)

    assert comprar((produto, 1), pagamento="bitcoin").status_code == 400

    assert loja.pedidos() == []
    assert loja.estoque(produto) == 1


def test_livro_registra_venda_e_devolucao(loja, comprar):
    produto = loja.criar_produto(estoque=3, preco="20000.00")

    comprar((produto, 2), pagamento="cartao")  # recusado: acima do limite

    assert loja.movimentos(produto) == [("inicial", 3), ("venda", -2), ("devolucao", 2)]


def test_banco_impede_segunda_devolucao_do_mesmo_pedido(loja, comprar):
    """A garantia não depende do código lembrar de conferir."""
    produto = loja.criar_produto(estoque=1, preco="20000.00")
    comprar((produto, 1))

    with pytest.raises(IntegrityError), loja.sessoes.begin() as db:
        db.add(
            StockMovement(
                product_id=produto, order_id=1, kind=MovementKind.RETURN, quantity=1
            )
        )


def test_banco_impede_estoque_negativo(loja):
    produto = loja.criar_produto(estoque=1)

    with pytest.raises(IntegrityError), loja.sessoes.begin() as db:
        db.get(Product, produto).stock = -1


def test_preco_do_pedido_nao_muda_com_reajuste(loja, comprar):
    produto = loja.criar_produto(estoque=5, preco="100.00")
    comprar((produto, 1))

    loja.reajustar(produto, "150.00")

    assert loja.itens_do_pedido(1) == [(produto, 1, "100.00")]


def test_total_esperado_divergente_nao_cobra(loja, comprar):
    """N8: o cliente viu um preço, o produto foi reajustado, e ele pagaria outro."""
    produto = loja.criar_produto(estoque=5, preco="100.00")
    loja.reajustar(produto, "150.00")

    resposta = comprar((produto, 1), expected_total=139.90)

    assert resposta.status_code == 409
    assert "189.90" in resposta.json()["detail"]
    assert loja.pedidos() == []
    assert loja.estoque(produto) == 5


def test_total_esperado_correto_e_aceito(loja, comprar):
    produto = loja.criar_produto(estoque=5, preco="100.00")

    assert comprar((produto, 1), expected_total=139.90).status_code == 201
