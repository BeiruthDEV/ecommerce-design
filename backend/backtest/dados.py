"""Demanda para o backtest: M5 (vendas reais do Walmart) ou sintética.

Fornecedores, custos, lotes e prazos são sempre simulados: o M5 não os traz.
"""

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ARQUIVOS_DO_M5 = ("sales_train_evaluation.csv", "sell_prices.csv")


@dataclass
class Dados:
    nome: str
    demanda: np.ndarray  # [produto, dia]
    preco: np.ndarray  # por produto
    custo: np.ndarray
    prazo: np.ndarray  # dias prometidos pelo fornecedor
    lote: np.ndarray


def sintetica(semente: int, produtos: int = 300, dias: int = 1100) -> Dados:
    """Vendas intermitentes, com semana, estação, tendência que muda e promoções."""
    rng = np.random.default_rng(semente)
    dia = np.arange(dias)
    media = rng.lognormal(0.2, 1.1, produtos)[:, None]
    semana = rng.dirichlet(np.array([3, 3, 3, 3, 4, 6, 6]) * 4.0, produtos)[:, dia % 7] * 7
    fase = rng.uniform(0, 2 * np.pi, (produtos, 1))
    estacao = 1 + rng.uniform(0, 0.4, (produtos, 1)) * np.sin(2 * np.pi * dia / 365 + fase)
    tendencia = np.exp(np.cumsum(rng.normal(0, 0.012, (produtos, dias)), axis=1))
    promocao = np.ones((produtos, dias))
    for p in range(produtos):
        for inicio in rng.integers(0, dias, dias // 120):
            promocao[p, inicio : inicio + 7] = rng.uniform(1.5, 3.5)
    esperado = media * semana * estacao * tendencia * promocao
    # Mais variável que Poisson, como vendas de verdade.
    demanda = rng.poisson(esperado * rng.gamma(2, 0.5, (produtos, dias)))
    preco = np.round(rng.lognormal(2.5, 0.8, produtos), 2)
    return _com_fornecedores(f"sintética, semente {semente}", demanda, preco, semente)


def m5(pasta: Path, loja: str, semente: int, produtos: int | None = None) -> Dados:
    faltando = [nome for nome in ARQUIVOS_DO_M5 if not (pasta / nome).exists()]
    if faltando:
        raise SystemExit(f"Faltam em {pasta}: {', '.join(faltando)}. Veja docs/previsao.md.")
    ids, linhas = [], []
    with (pasta / ARQUIVOS_DO_M5[0]).open(newline="") as arquivo:
        leitor = csv.reader(arquivo)
        cabecalho = next(leitor)
        primeiro = cabecalho.index("d_1")
        for linha in leitor:
            if linha[cabecalho.index("store_id")] == loja:
                ids.append(linha[cabecalho.index("item_id")])
                linhas.append(np.array(linha[primeiro:], dtype=np.int32))
    if not ids:
        raise SystemExit(f"Loja {loja} não encontrada no M5.")
    demanda = np.stack(linhas)
    preco = _precos_do_m5(pasta, loja, ids)
    if produtos and produtos < len(ids):
        # Sorteio, e não "os que mais vendem": escolher pelo resultado seria vazamento.
        escolha = np.sort(np.random.default_rng(semente).choice(len(ids), produtos, False))
        demanda, preco = demanda[escolha], preco[escolha]
    return _com_fornecedores(f"M5, loja {loja}", demanda, preco, semente)


def _precos_do_m5(pasta: Path, loja: str, ids: list[str]) -> np.ndarray:
    """Primeiro preço de cada item: o último seria informação do futuro."""
    primeiros: dict[str, tuple[int, float]] = {}
    with (pasta / ARQUIVOS_DO_M5[1]).open(newline="") as arquivo:
        for linha in csv.DictReader(arquivo):
            if linha["store_id"] == loja:
                semana, item = int(linha["wm_yr_wk"]), linha["item_id"]
                if item not in primeiros or semana < primeiros[item][0]:
                    primeiros[item] = (semana, float(linha["sell_price"]))
    return np.array([primeiros[item][1] for item in ids])


def _com_fornecedores(nome: str, demanda, preco, semente: int) -> Dados:
    rng = np.random.default_rng([semente, 1])
    produtos = len(preco)
    fornecedor = rng.integers(0, 10, produtos)
    prazo = rng.integers(3, 15, 10)[fornecedor]
    lote = rng.choice([1, 6, 12, 24], produtos, p=[0.3, 0.3, 0.25, 0.15])
    custo = np.round(preco * rng.uniform(0.55, 0.8, produtos), 2).clip(0.01)
    return Dados(nome, demanda, preco, custo, prazo, lote)
