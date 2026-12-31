"""Quanto comprar hoje. As duas políticas recebem a mesma situação e o mesmo orçamento."""

import math
from dataclasses import dataclass

import numpy as np

from app.replenishment.forecast import forecast_demand, tail_probabilities

# De quanto em quanto tempo se decide a compra. O pedido de hoje precisa durar até a
# chegada do próximo: prazo do fornecedor mais este intervalo.
REVIEW_DAYS = 7
REFERENCE_WINDOW = 56


@dataclass
class Situation:
    """O que se sabe na manhã da decisão. Um valor por produto, exceto o orçamento."""

    sales: np.ndarray  # [produto, dia], até ontem
    in_stock: np.ndarray  # [produto, dia]: dava para vender nesse dia?
    position: np.ndarray  # em estoque mais o que já foi pedido e não chegou
    lead_days: np.ndarray
    lot: np.ndarray  # só se compra em múltiplos dele
    cost: np.ndarray  # por unidade
    margin: np.ndarray  # lucro por unidade vendida
    budget: float

    @property
    def horizon(self) -> np.ndarray:
        return self.lead_days + REVIEW_DAYS


def reorder_point(s: Situation, safety: float) -> np.ndarray:
    """Referência: média recente até a próxima chegada, mais `safety` desvios padrão."""
    sales, seen = s.sales[:, -REFERENCE_WINDOW:], s.in_stock[:, -REFERENCE_WINDOW:]
    days = np.maximum(seen.sum(axis=1), 1)
    mean = (sales * seen).sum(axis=1) / days
    deviation = np.sqrt((((sales - mean[:, None]) ** 2) * seen).sum(axis=1) / days)
    target = mean * s.horizon + safety * deviation * np.sqrt(s.horizon)
    lots = np.ceil(np.maximum(target - s.position, 0) / s.lot).astype(int)

    # Orçamento curto: atende primeiro quem vai zerar antes.
    order, left = np.zeros(len(lots), dtype=int), s.budget
    cover = s.position / np.maximum(mean, 1e-9)
    for product in np.argsort(cover, kind="stable"):
        price = s.cost[product] * s.lot[product]
        bought = min(lots[product], math.floor(left / price + 1e-9))
        order[product] = bought * s.lot[product]
        left -= bought * price
    return order


def expected_gain(s: Situation, idle_cost: float) -> np.ndarray:
    """Compra lote a lote, sempre o de maior ganho esperado por real, até acabar o dinheiro.

    O ganho de um lote é o lucro das unidades que devem ser vendidas antes da próxima
    chegada, menos `idle_cost` vezes o custo das que devem sobrar. Cada lote a mais do
    mesmo produto vale menos que o anterior, então a ordem por ganho nunca pula lotes.
    """
    forecast = forecast_demand(s.sales, s.in_stock, s.horizon)
    spread = np.sqrt(forecast.mean * forecast.dispersion)
    enough = np.ceil(forecast.mean + 6 * spread).astype(int) + 1
    tail = tail_probabilities(forecast, int(enough.max()))
    # Vendas esperadas com k unidades: soma de P(demanda > j) para j < k.
    sold = np.concatenate([np.zeros((len(tail), 1)), np.cumsum(tail, axis=1)], axis=1)

    options = []
    for product in range(len(s.lot)):
        lot, start = int(s.lot[product]), int(s.position[product])
        lots = max(0, math.ceil((enough[product] - start) / lot))
        if not lots:
            continue
        levels = np.minimum(start + lot * np.arange(lots + 1), sold.shape[1] - 1)
        extra = np.diff(sold[product, levels])
        price = s.cost[product] * lot
        gain = s.margin[product] * extra - idle_cost * s.cost[product] * (lot - extra)
        options += [(-g / price, product, price) for g in gain if g > 0]

    order, left, closed = np.zeros(len(s.lot), dtype=int), s.budget, set()
    for _, product, price in sorted(options):
        if product in closed:
            continue
        if price > left + 1e-9:
            closed.add(product)  # sem este lote, os seguintes do produto não fazem sentido
            continue
        order[product] += s.lot[product]
        left -= price
    return order
