"""Casos que já funcionam hoje.

Provam que o ambiente de teste está correto: se estes passam e os de
test_falhas_conhecidas.py falham, o defeito está no app, não na montagem do teste.
"""


def test_compra_da_ultima_unidade_baixa_o_estoque(loja, comprar):
    produto = loja.criar_produto(estoque=1)

    resposta = comprar((produto, 1))

    assert resposta.status_code == 201
    assert resposta.json()["status"] == "Pago"
    assert loja.estoque(produto) == 0


def test_segunda_compra_em_sequencia_e_recusada(loja, comprar):
    """Mesmo cenário da falha 1, sem simultaneidade."""
    produto = loja.criar_produto(estoque=1)

    respostas = [comprar((produto, 1)), comprar((produto, 1))]

    assert [r.status_code for r in respostas] == [201, 400]
    assert loja.unidades_vendidas(produto) == 1
    assert loja.estoque(produto) == 0
