"""Os sete casos de test_order_stock.py, criados com o front-end novo, sobre a API atual.

Os dois de reativação mudaram de resultado: cancelado agora é definitivo.
"""

import pytest


@pytest.fixture
def notebook(loja):
    return loja.criar_produto(estoque=5, preco="6899.90")


@pytest.fixture
def headset(loja):
    return loja.criar_produto(estoque=5, preco="399.90")


@pytest.fixture
def estoques(loja, notebook, headset):
    return lambda: [loja.estoque(notebook), loja.estoque(headset)]


def test_pedido_pago_mantem_a_baixa(comprar, headset, estoques):
    assert comprar((headset, 2)).json()["status"] == "Pago"
    assert estoques() == [5, 3]


def test_cartao_recusado_devolve_todos_os_itens(comprar, notebook, headset, estoques):
    assert comprar((notebook, 2), (headset, 1)).json()["status"] == "Cancelado"
    assert estoques() == [5, 5]


def test_cancelamento_manual_devolve_todos_os_itens(
    comprar, mudar_status, notebook, headset, estoques
):
    comprar((notebook, 1), (headset, 3), pagamento="pix")
    assert estoques() == [4, 2]

    mudar_status(1, "Cancelado")

    assert estoques() == [5, 5]


def test_cancelar_duas_vezes_devolve_uma(comprar, mudar_status, headset, estoques):
    comprar((headset, 3), pagamento="pix")
    mudar_status(1, "Cancelado")

    assert mudar_status(1, "Cancelado").status_code == 409
    assert estoques() == [5, 5]


def test_enviar_e_entregar_nao_mexem_no_estoque(comprar, mudar_status, headset, estoques):
    comprar((headset, 3))
    for status in ("Enviado", "Entregue"):
        assert mudar_status(1, status).status_code == 200

    assert estoques() == [5, 2]


@pytest.mark.parametrize("vendido_nesse_meio_tempo", [0, 4], ids=["com_estoque", "sem_estoque"])
@pytest.mark.parametrize("status", ["Pendente", "Pago"])
def test_cancelado_nao_volta_atras(
    loja, comprar, mudar_status, headset, estoques, status, vendido_nesse_meio_tempo
):
    """Antes, reativar baixava o estoque de novo. O gateway já encerrou ou estornou a cobrança,
    então o pedido voltaria sem pagamento. Quem mudou de ideia faz outra compra."""
    comprar((headset, 3), pagamento="pix")
    mudar_status(1, "Cancelado")
    if vendido_nesse_meio_tempo:
        comprar((headset, vendido_nesse_meio_tempo), pagamento="pix")

    assert mudar_status(1, status).status_code == 409
    assert estoques() == [5, 5 - vendido_nesse_meio_tempo]
    assert loja.pedidos()[0].status == "Cancelado"
