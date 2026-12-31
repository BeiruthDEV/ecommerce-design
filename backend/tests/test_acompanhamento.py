"""O cliente acompanha o próprio pedido, e só ele, com o código recebido na compra."""

import uuid

import pytest


@pytest.fixture
def acompanhar(cliente):
    return lambda codigo: cliente.get("/tracking", headers={"Tracking-Code": codigo})


def test_codigo_da_compra_mostra_o_pedido_e_as_mudancas(loja, comprar, acompanhar, mudar_status):
    produto = loja.criar_produto(estoque=5)
    codigo = comprar((produto, 2)).json()["tracking_code"]
    mudar_status(1, "Enviado")

    pedido = acompanhar(codigo).json()

    assert (pedido["id"], pedido["status"], pedido["total"]) == (1, "Enviado", 239.9)
    assert [(i["product_id"], i["quantity"]) for i in pedido["items"]] == [(produto, 2)]


def test_cada_codigo_abre_so_o_seu_pedido(loja, comprar, acompanhar):
    produto = loja.criar_produto(estoque=5)
    codigos = [comprar((produto, 1)).json()["tracking_code"] for _ in range(3)]

    assert len(set(codigos)) == 3
    assert [acompanhar(codigo).json()["id"] for codigo in codigos] == [1, 2, 3]


def test_codigo_inventado_nao_mostra_nada(loja, comprar, acompanhar):
    comprar((loja.criar_produto(estoque=1), 1))

    resposta = acompanhar(str(uuid.uuid4()))

    assert resposta.status_code == 404
    assert resposta.json() == {"detail": "Pedido nao encontrado"}


@pytest.mark.parametrize("codigo", ["1", "", "%", "' OR 1=1 --"])
def test_codigo_malformado_e_recusado(loja, comprar, acompanhar, codigo):
    comprar((loja.criar_produto(estoque=1), 1))

    assert acompanhar(codigo).status_code == 422


def test_sem_codigo_nao_ha_resposta(loja, comprar, cliente):
    comprar((loja.criar_produto(estoque=1), 1))

    assert cliente.get("/tracking").status_code == 422


def test_codigo_vazado_nao_revela_quem_comprou(loja, comprar, acompanhar):
    codigo = comprar((loja.criar_produto(estoque=1), 1)).json()["tracking_code"]

    resposta = acompanhar(codigo)

    assert resposta.status_code == 200
    for dado in ("Ana Teste", "ana@example.com", "Rua A, 10"):
        assert dado not in resposta.text


def test_repetir_a_compra_devolve_o_mesmo_codigo(loja, comprar):
    """Se a primeira resposta se perdeu na rede, o cliente ainda recebe o código."""
    produto = loja.criar_produto(estoque=5)

    primeira, segunda = [comprar((produto, 1), chave="compra-da-ana") for _ in range(2)]

    assert (primeira.status_code, segunda.status_code) == (201, 200)
    assert primeira.json()["tracking_code"] == segunda.json()["tracking_code"]


def test_rotas_administrativas_nao_mostram_o_codigo(loja, comprar, deposito, mudar_status):
    codigo = comprar((loja.criar_produto(estoque=1), 1)).json()["tracking_code"]

    for resposta in (
        deposito("GET", "/orders"),
        deposito("GET", "/orders/1"),
        mudar_status(1, "Enviado"),
    ):
        assert resposta.status_code == 200
        assert codigo not in resposta.text


def test_codigo_nao_da_acesso_administrativo(loja, comprar, cliente):
    codigo = comprar((loja.criar_produto(estoque=1), 1)).json()["tracking_code"]
    cabecalhos = {"Authorization": f"Bearer {codigo}", "Tracking-Code": codigo}

    assert cliente.get("/orders/1", headers=cabecalhos).status_code == 401


def test_resposta_nao_fica_em_cache(loja, comprar, acompanhar):
    """O endereço é o mesmo para todos: um cache no caminho entregaria o pedido de outra pessoa."""
    codigo = comprar((loja.criar_produto(estoque=1), 1)).json()["tracking_code"]

    assert acompanhar(codigo).headers["Cache-Control"] == "no-store"
