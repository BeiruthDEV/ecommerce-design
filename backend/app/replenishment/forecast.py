"""Previsão de demanda com incerteza, só com o que já foi observado.

Nível recente (média com peso maior para os últimos dias) vezes o perfil do dia da semana.
A incerteza não é suposta: vem do tamanho dos erros que esta mesma previsão teria cometido
no passado do produto.
"""

from dataclasses import dataclass

import numpy as np

HALF_LIFE_DAYS = 28
HISTORY_DAYS = 364
WEEK = 7
# Peso do comportamento geral da loja na estimativa de um produto com poucas vendas.
PRIOR_SALES = 50.0
PRIOR_ERRORS = 8.0
DEFAULT_DISPERSION = 3.0  # loja nova demais para medir os próprios erros


@dataclass
class Forecast:
    mean: np.ndarray  # demanda esperada no horizonte, por produto
    dispersion: np.ndarray  # variância dividida pela média; sempre acima de 1


def forecast_demand(sales: np.ndarray, in_stock: np.ndarray, horizon: np.ndarray) -> Forecast:
    """`sales[produto, dia]` até ontem; `in_stock` marca os dias em que dava para vender.

    Dia sem estoque não é dia sem demanda: fica fora da conta em vez de virar zero.
    """
    sales, in_stock = sales[:, -HISTORY_DAYS:].astype(float), in_stock[:, -HISTORY_DAYS:]
    days = sales.shape[1]
    # Posição na semana contada a partir de hoje: 0 é hoje, 6 é ontem.
    position = (np.arange(days) - days) % WEEK
    profile = _weekday_profile(sales, in_stock, position)

    level = _level(sales, in_stock, profile[:, position], days)
    mean = level * _season(profile, 0, horizon)

    # Refaz a previsão em datas passadas e compara com o que aconteceu depois.
    error, expected, count = (np.zeros(len(sales)) for _ in range(3))
    longest = int(horizon.max())
    for origin in range(max(WEEK * 8, days - 26 * WEEK), days - longest + 1, WEEK):
        past = _level(sales, in_stock, profile[:, position], origin)
        predicted = past * _season(profile, int(position[origin]), horizon)
        window = np.arange(origin, days)
        inside = window[None, :] < origin + horizon[:, None]
        seen = in_stock[:, window]
        actual = np.where(inside, sales[:, window], 0).sum(axis=1)
        complete = (seen | ~inside).all(axis=1)
        error += np.where(complete, (actual - predicted) ** 2, 0)
        expected += np.where(complete, predicted, 0)
        count += complete
    if not expected.sum():
        return Forecast(mean, np.full(len(mean), DEFAULT_DISPERSION))
    # Produto com poucas previsões passadas herda parte do erro típico da loja.
    shared = error.sum() / expected.sum()
    typical = PRIOR_ERRORS * expected.sum() / count.sum()
    dispersion = (error + typical * shared) / (expected + typical)
    return Forecast(mean, np.maximum(dispersion, 1.05))


def tail_probabilities(forecast: Forecast, size: int) -> np.ndarray:
    """P(demanda > k) para k de 0 a size-1, por produto (binomial negativa)."""
    r = np.maximum(forecast.mean, 1e-6) / (forecast.dispersion - 1)
    p = 1 / forecast.dispersion
    k = np.arange(1, size)
    # Em logaritmo: p ** r some para demandas altas.
    steps = np.log((k - 1 + r[:, None]) / k) + np.log1p(-p)[:, None]
    log_pmf = np.concatenate([np.zeros((len(r), 1)), np.cumsum(steps, axis=1)], axis=1)
    log_pmf += (r * np.log(p))[:, None]
    return np.clip(1 - np.cumsum(np.exp(log_pmf), axis=1), 0, 1)


def _weekday_profile(sales, in_stock, position) -> np.ndarray:
    """Quanto cada dia da semana vende em relação à média; perto de 1 sem evidência."""
    one_hot = np.eye(WEEK)[position]
    sold = (sales * in_stock) @ one_hot
    open_days = in_stock.astype(float) @ one_hot
    store = sold.sum(axis=0) / np.maximum(open_days.sum(axis=0), 1)
    store = store / store.mean() if store.mean() else np.ones(WEEK)
    average = sold.sum(axis=1) / np.maximum(open_days.sum(axis=1), 1)
    usual = average[:, None] * open_days
    prior = PRIOR_SALES / WEEK
    return (sold + prior * store) / np.maximum(usual + prior, 1e-9)


def _level(sales, in_stock, seasonal, until: int) -> np.ndarray:
    """Venda diária sem o efeito do dia da semana, usando só os dias antes de `until`."""
    age = until - 1 - np.arange(until)
    weight = 0.5 ** (age / HALF_LIFE_DAYS) * in_stock[:, :until]
    return (weight * sales[:, :until]).sum(axis=1) / np.maximum(
        (weight * seasonal[:, :until]).sum(axis=1), 1e-9
    )


def _season(profile, start: int, horizon) -> np.ndarray:
    """Soma do perfil nos próximos `horizon` dias."""
    ahead = (start + np.arange(int(horizon.max()))) % WEEK
    inside = np.arange(int(horizon.max()))[None, :] < horizon[:, None]
    return (profile[:, ahead] * inside).sum(axis=1)
