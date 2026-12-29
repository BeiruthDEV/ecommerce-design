"""Previsão, políticas de compra e o próprio backtest."""

import csv
from datetime import timedelta

import numpy as np
import pytest
from sqlalchemy import text

from app.purchasing.service import today
from app.replenishment.forecast import Forecast, forecast_demand, tail_probabilities
from app.replenishment.policies import Situation, expected_gain, reorder_point
from app.replenishment.service import _history
from backtest.dados import m5, sintetica
from backtest.simulacao import AQUECIMENTO, simular

POLITICAS = [(reorder_point, 2.0), (expected_gain, 0.01)]


def situacao(vendas, posicao, *, orcamento=1e9, lote=1, custo=10.0, margem=5.0, com_estoque=None):
    n = len(vendas)
    return Situation(
        sales=np.array(vendas, dtype=float),
        in_stock=np.ones_like(vendas, dtype=bool) if com_estoque is None else com_estoque,
        position=np.array(posicao),
        lead_days=np.full(n, 7),
        lot=np.full(n, lote),
        cost=np.full(n, custo),
        margin=np.full(n, margem),
        budget=orcamento,
    )


@pytest.mark.parametrize("politica, parametro", POLITICAS)
def test_decisao_nao_enxerga_o_futuro(politica, parametro):
    """Muda toda a demanda a partir de um dia: nenhuma decisão até ali pode mudar."""
    dados = sintetica(semente=3, produtos=20, dias=500)
    inicio, corte, fim = 420, 455, 490

    def decisoes(demanda):
        dados.demanda, registro = demanda, []

        def espia(s):
            registro.append((s.sales.shape[1], politica(s, parametro)))
            return registro[-1][1]

        simular(dados, espia, inicio, fim, orcamento_semanal=1e5, semente=3)
        return registro

    original = dados.demanda
    alterada = original.copy()
    alterada[:, corte:] = 500
    antes, depois = decisoes(original), decisoes(alterada)

    ate_o_corte = [(a, d) for a, d in zip(antes, depois, strict=True) if a[0] <= corte]
    assert len(ate_o_corte) == (corte - inicio + AQUECIMENTO) // 7 + 1
    assert all((a[1] == d[1]).all() for a, d in ate_o_corte)
    # E o teste enxergaria um vazamento: depois do corte as decisões mudam.
    assert any((a[1] != d[1]).any() for a, d in zip(antes, depois, strict=True) if a[0] > corte)


def test_politica_so_conhece_as_proprias_vendas():
    """Se deixou faltar, não descobre quanto teria vendido."""
    dados = sintetica(semente=3, produtos=5, dias=300)
    dados.demanda[:] = 10
    vistas = []

    def nunca_compra(s):
        vistas.append(s)
        return np.zeros(5, dtype=int)

    resultado = simular(dados, nunca_compra, 200, 280, orcamento_semanal=0, semente=3)

    assert vistas[-1].sales[:, -7:].sum() == 0
    assert not vistas[-1].in_stock[:, -7:].any()
    assert (resultado.vendas < resultado.demanda).all()


@pytest.mark.parametrize("politica, parametro", POLITICAS)
def test_respeita_lote_e_orcamento(politica, parametro):
    vendas = np.random.default_rng(0).poisson(5, (30, 200))
    s = situacao(vendas, [0] * 30, orcamento=2000, lote=12)

    pedido = politica(s, parametro)

    assert (pedido % 12 == 0).all()
    assert 0 < (pedido * s.cost).sum() <= 2000


@pytest.mark.parametrize("politica, parametro", POLITICAS)
def test_quem_tem_bastante_nao_compra(politica, parametro):
    vendas = np.random.default_rng(0).poisson(5, (2, 200))

    pedido = politica(situacao(vendas, [0, 1000]), parametro)

    assert pedido[0] >= 5 * 14 and pedido[1] == 0


def test_orcamento_curto_vai_para_o_que_da_mais_lucro():
    vendas = np.random.default_rng(0).poisson(5, (2, 200))
    s = situacao(vendas, [0, 0], orcamento=300)
    s.margin = np.array([1.0, 9.0])

    pedido = expected_gain(s, 0.01)

    assert pedido[1] > pedido[0]


def test_nao_compra_o_que_da_prejuizo():
    vendas = np.random.default_rng(0).poisson(5, (1, 200))

    assert expected_gain(situacao(vendas, [0], margem=-1.0), 0.01)[0] == 0


def test_dia_sem_estoque_nao_vira_falta_de_demanda():
    vendas = np.full((1, 200), 10)
    com_estoque = np.ones_like(vendas, dtype=bool)
    vendas[:, -20:], com_estoque[:, -20:] = 0, False

    previsao = forecast_demand(vendas, com_estoque, np.array([14]))

    assert previsao.mean[0] == pytest.approx(140, rel=0.02)


def test_previsao_segue_o_dia_da_semana():
    """Vende só em um dia da semana: três dias à frente podem conter esse dia ou não."""
    vendas = np.zeros((1, 210))
    vendas[0, 1::7] = 70  # amanhã, contando a partir de hoje (dia 210 ≡ 0)

    com_o_dia = forecast_demand(vendas, vendas >= 0, np.array([2])).mean[0]
    sem_o_dia = forecast_demand(vendas, vendas >= 0, np.array([1])).mean[0]

    assert com_o_dia > 50 and sem_o_dia < 10


@pytest.mark.parametrize("media, dispersao", [(0.3, 1.2), (20, 3), (5000, 4)])
def test_distribuicao_tem_a_media_e_a_variancia_pedidas(media, dispersao):
    """Inclusive com demanda alta, onde a conta direta viraria zero."""
    previsao = Forecast(np.array([float(media)]), np.array([float(dispersao)]))
    k = np.arange(20000)

    cauda = tail_probabilities(previsao, len(k))[0]

    assert cauda.sum() == pytest.approx(media, rel=1e-3)
    assert 2 * (k * cauda).sum() + cauda.sum() - media**2 == pytest.approx(
        media * dispersao, rel=1e-2
    )


def test_leitor_do_m5(tmp_path):
    """Arquivos no formato oficial. O preço é o da primeira semana, não o mais recente."""
    dias = [f"d_{i}" for i in range(1, 6)]
    tabelas = {
        "sales_train_evaluation.csv": [
            ["id", "item_id", "dept_id", "cat_id", "store_id", "state_id", *dias],
            ["x", "A", "d", "c", "CA_1", "CA", 1, 2, 3, 4, 5],
            ["x", "A", "d", "c", "TX_1", "TX", 9, 9, 9, 9, 9],
            ["x", "B", "d", "c", "CA_1", "CA", 0, 0, 1, 0, 0],
        ],
        "sell_prices.csv": [
            ["store_id", "item_id", "wm_yr_wk", "sell_price"],
            ["CA_1", "A", 11102, 9.0],
            ["CA_1", "A", 11101, 5.0],
            ["CA_1", "B", 11101, 2.5],
            ["TX_1", "A", 11101, 7.0],
        ],
    }
    for nome, linhas in tabelas.items():
        with (tmp_path / nome).open("w", newline="") as arquivo:
            csv.writer(arquivo).writerows(linhas)

    dados = m5(tmp_path, "CA_1", semente=1)

    assert dados.demanda.tolist() == [[1, 2, 3, 4, 5], [0, 0, 1, 0, 0]]
    assert dados.preco.tolist() == [5.0, 2.5]


# Sugestão pela API


@pytest.fixture
def com_fornecedor(deposito):
    def _com_fornecedor(produto: int, **termos) -> None:
        fornecedor = deposito("POST", "/suppliers", name="Fornecedor").json()["id"]
        corpo = {"supplier_id": fornecedor, "lead_days": 7, "lot": 6, "unit_cost": 40} | termos
        assert deposito("PUT", f"/products/{produto}/supply-terms", **corpo).status_code == 200

    return _com_fornecedor


@pytest.fixture
def sugerir(deposito):
    def _sugerir(orcamento=100000, politica="ponto_de_reposicao") -> dict[int, int]:
        resposta = deposito(
            "GET", f"/replenishment/suggestions?budget={orcamento}&policy={politica}"
        )
        assert resposta.status_code == 200
        return {s["product_id"]: s["quantity"] for s in resposta.json()}

    return _sugerir


def vender_por_dias(loja, comprar, produto: int, dias: int) -> None:
    for _ in range(dias):
        assert comprar((produto, 2)).status_code == 201
        loja.avancar_tempo(days=1)


@pytest.mark.parametrize("politica", ["ponto_de_reposicao", "ganho_esperado"])
def test_sugere_reposicao_do_que_vende(loja, comprar, com_fornecedor, sugerir, politica):
    vendido, parado, sem_fornecedor = (loja.criar_produto(estoque=20) for _ in range(3))
    com_fornecedor(vendido)
    com_fornecedor(parado)
    vender_por_dias(loja, comprar, vendido, 10)

    sugestoes = sugerir(politica=politica)

    # Vende 2 por dia, zerou, e precisa durar 14 dias.
    assert set(sugestoes) == {vendido}
    assert sugestoes[vendido] >= 24 and sugestoes[vendido] % 6 == 0
    assert loja.estoque(vendido) == 0, "sugerir não pode comprar nem mexer no estoque"


def test_compra_a_caminho_desconta_da_sugestao(loja, comprar, com_fornecedor, sugerir, deposito):
    produto = loja.criar_produto(estoque=20)
    com_fornecedor(produto)
    vender_por_dias(loja, comprar, produto, 10)
    antes = sugerir()[produto]

    deposito(
        "POST",
        "/purchase-orders",
        supplier_id=1,
        lines=[
            {
                "product_id": produto,
                "quantity": antes,
                "unit_cost": 40,
                "expected_on": (today() + timedelta(days=7)).isoformat(),
            }
        ],
    )

    assert sugerir() == {}


def test_venda_cancelada_nao_conta_como_demanda(loja, comprar, com_fornecedor, sugerir, mudar_status):
    produto = loja.criar_produto(estoque=5)
    com_fornecedor(produto)
    pedido = comprar((produto, 5)).json()["id"]
    mudar_status(pedido, "Cancelado")
    loja.avancar_tempo(days=1)

    assert sugerir() == {}


def test_historico_termina_ontem(loja, comprar):
    """Hoje ainda não acabou: contá-lo como um dia inteiro derrubaria a média."""
    produto = loja.criar_produto(estoque=100)
    comprar((produto, 2))
    loja.avancar_tempo(days=1)
    comprar((produto, 5))

    with loja.sessoes() as db:
        vendas, com_estoque = _history(db, [produto], np.array([93]))

    assert vendas[0, -2:].tolist() == [0, 2]
    assert com_estoque[0, -2:].tolist() == [False, True]


def test_condicoes_de_compra_podem_ser_trocadas(loja, com_fornecedor, engine):
    produto = loja.criar_produto(estoque=1)
    com_fornecedor(produto)
    com_fornecedor(produto, lot=12)

    with engine.connect() as conexao:
        assert conexao.scalar(text("SELECT lot FROM supply_terms")) == 12


@pytest.mark.parametrize(
    "metodo, rota", [("GET", "/replenishment/suggestions?budget=1"), ("PUT", "/products/1/supply-terms")]
)
def test_reposicao_exige_administrador(cliente, metodo, rota):
    assert cliente.request(metodo, rota, json={}).status_code == 401
