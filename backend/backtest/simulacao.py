"""Uma loja simulada dia a dia. A política decide com o que ela mesma observou."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from app.replenishment.policies import REVIEW_DAYS, Situation
from backtest.dados import Dados

# Fornecedores atrasam: 15% dos pedidos chegam de 1 a 7 dias depois do prometido.
CHANCE_DE_ATRASO = 0.15
ATRASO_MAXIMO = 7
CUSTO_ANUAL_DO_ESTOQUE = 0.25
AQUECIMENTO = 28


@dataclass
class Resultado:
    """Totais por produto no período medido."""

    demanda: np.ndarray
    vendas: np.ndarray
    estoque_medio: np.ndarray  # em dinheiro, a preço de custo
    dias: int
    lucro_unitario: np.ndarray

    @property
    def atendimento(self) -> float:
        return self.vendas.sum() / self.demanda.sum()

    @property
    def lucro_por_produto(self) -> np.ndarray:
        """Margem das vendas menos o custo de manter o estoque parado."""
        parado = self.estoque_medio * CUSTO_ANUAL_DO_ESTOQUE * self.dias / 365
        return self.vendas * self.lucro_unitario - parado

    @property
    def margem_perdida(self) -> float:
        return float(((self.demanda - self.vendas) * self.lucro_unitario).sum())


def simular(
    dados: Dados,
    politica: Callable[[Situation], np.ndarray],
    inicio: int,
    fim: int,
    orcamento_semanal: float,
    semente: int,
) -> Resultado:
    """Mede de `inicio` a `fim`; os `AQUECIMENTO` dias anteriores rodam sem contar.

    Até o aquecimento a política conhece as vendas reais. Dali em diante só vê as próprias
    vendas: se deixou faltar, não fica sabendo quanto teria vendido.
    """
    comeco = inicio - AQUECIMENTO
    produtos = len(dados.preco)
    vistas = dados.demanda[:, :fim].copy()
    vistas[:, comeco:] = 0  # o futuro não existe na memória da política
    com_estoque = np.ones((produtos, fim), dtype=bool)
    com_estoque[:, comeco:] = False
    # Zeros antes da primeira venda são de um produto que ainda não existia.
    com_estoque[:, :comeco] = np.cumsum(vistas[:, :comeco], axis=1) > 0

    # Ponto de partida igual para todas: duas semanas além do prazo, pela média recente.
    recente = dados.demanda[:, comeco - 56 : comeco].mean(axis=1)
    estoque = np.ceil(recente * (dados.prazo + 14)).astype(int)
    a_caminho = np.zeros((produtos, fim + 60), dtype=int)
    # Atrasos sorteados antes: são os mesmos para qualquer política comparada.
    rng = np.random.default_rng([semente, 2])
    atraso = np.where(
        rng.random((produtos, fim)) < CHANCE_DE_ATRASO,
        rng.integers(1, ATRASO_MAXIMO + 1, (produtos, fim)),
        0,
    )
    parado = np.zeros(produtos)

    for dia in range(comeco, fim):
        estoque = estoque + a_caminho[:, dia]
        if (dia - comeco) % REVIEW_DAYS == 0:
            pedido = politica(
                Situation(
                    sales=vistas[:, :dia],
                    in_stock=com_estoque[:, :dia],
                    position=estoque + a_caminho[:, dia + 1 :].sum(axis=1),
                    lead_days=dados.prazo,
                    lot=dados.lote,
                    cost=dados.custo,
                    margin=dados.preco - dados.custo,
                    budget=orcamento_semanal,
                )
            )
            assert (pedido % dados.lote == 0).all() and (pedido >= 0).all()
            assert (pedido * dados.custo).sum() <= orcamento_semanal + 1e-6
            a_caminho[np.arange(produtos), dia + dados.prazo + atraso[:, dia]] += pedido
        vendido = np.minimum(dados.demanda[:, dia], estoque)
        # Terminar o dia com zero esconde a demanda, mesmo que tenha vendido algo.
        com_estoque[:, dia] = estoque > vendido
        estoque = estoque - vendido
        vistas[:, dia] = vendido
        if dia >= inicio:
            parado += estoque * dados.custo

    return Resultado(
        demanda=dados.demanda[:, inicio:fim].sum(axis=1),
        vendas=vistas[:, inicio:fim].sum(axis=1),
        estoque_medio=parado / (fim - inicio),
        dias=fim - inicio,
        lucro_unitario=dados.preco - dados.custo,
    )
