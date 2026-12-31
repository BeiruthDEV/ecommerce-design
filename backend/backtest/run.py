"""Backtest de reposição: python -m backtest.run --sintetico

Escolhe o parâmetro de cada política nas semanas de validação e só depois mede, uma vez,
nas semanas de teste, que são posteriores.
"""

import argparse
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import numpy as np

from app.replenishment.forecast import forecast_demand, tail_probabilities
from app.replenishment.policies import REVIEW_DAYS, expected_gain, reorder_point
from backtest.dados import Dados, m5, sintetica
from backtest.simulacao import AQUECIMENTO, Resultado, simular

VALIDACAO, TESTE = 12 * 7, 26 * 7
POLITICAS: dict[str, tuple[Callable, str, list[float]]] = {
    "Ponto de reposição": (reorder_point, "safety", [0, 0.5, 1, 1.5, 2, 2.5, 3, 4, 5, 6, 8]),
    "Ganho esperado": (
        expected_gain,
        "idle_cost",
        [0.0005, 0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.4],
    ),
}
REFERENCIA, PROPOSTA = POLITICAS


@dataclass
class Avaliacao:
    dados: Dados
    escolhidos: dict[str, float]
    teste: dict[str, Resultado]
    curvas: dict[str, list[Resultado]]  # todos os parâmetros, no período de teste

    @property
    def ganho_por_produto(self) -> np.ndarray:
        return (
            self.teste[PROPOSTA].lucro_por_produto - self.teste[REFERENCIA].lucro_por_produto
        )

    def perda_com_o_mesmo_estoque(self) -> tuple[float, float]:
        """Margem perdida pela proposta e pela referência, para o mesmo dinheiro parado.

        Sem isso, uma política pareceria melhor só por comprar mais.
        """
        proposta = self.teste[PROPOSTA]
        pontos = sorted(
            (r.estoque_medio.sum(), r.margem_perdida) for r in self.curvas[REFERENCIA]
        )
        estoques, perdas = zip(*pontos, strict=True)
        return proposta.margem_perdida, float(
            np.interp(proposta.estoque_medio.sum(), estoques, perdas)
        )


def orcamento(dados: Dados, ate: int, folga: float) -> float:
    """Uma semana de demanda típica do último ano conhecido, a preço de custo."""
    media = dados.demanda[:, max(0, ate - 364) : ate].mean(axis=1)
    return float((media * REVIEW_DAYS * dados.custo).sum() * folga)


def avaliar(dados: Dados, folga: float, semente: int) -> Avaliacao:
    fim = dados.demanda.shape[1]
    teste, validacao = fim - TESTE, fim - TESTE - VALIDACAO
    verba = orcamento(dados, validacao - AQUECIMENTO, folga)
    escolhidos, resultados, curvas = {}, {}, {}
    for nome, (politica, parametro, valores) in POLITICAS.items():
        opcoes = [partial(politica, **{parametro: valor}) for valor in valores]
        lucros = [
            simular(dados, o, validacao, teste, verba, semente).lucro_por_produto.sum()
            for o in opcoes
        ]
        melhor = int(np.argmax(lucros))
        curvas[nome] = [simular(dados, o, teste, fim, verba, semente) for o in opcoes]
        escolhidos[nome], resultados[nome] = valores[melhor], curvas[nome][melhor]
    return Avaliacao(dados, escolhidos, resultados, curvas)


def qualidade_da_previsao(dados: Dados) -> tuple[float, float, float]:
    """Erro relativo da previsão e da média de 56 dias, e cobertura do limite de 90%."""
    fim = dados.demanda.shape[1]
    horizonte = dados.prazo + REVIEW_DAYS
    erro = erro_da_media = total = cobertos = previstos = 0.0
    for origem in range(fim - TESTE, fim - int(horizonte.max()), REVIEW_DAYS):
        passado = dados.demanda[:, :origem]
        previsao = forecast_demand(passado, np.ones_like(passado, dtype=bool), horizonte)
        real = np.array(
            [d[origem : origem + h].sum() for d, h in zip(dados.demanda, horizonte, strict=True)]
        )
        media = passado[:, -56:].mean(axis=1) * horizonte
        erro += np.abs(previsao.mean - real).sum()
        erro_da_media += np.abs(media - real).sum()
        total += real.sum()
        tamanho = int((previsao.mean + 8 * np.sqrt(previsao.mean * previsao.dispersion)).max())
        limite = (tail_probabilities(previsao, tamanho + 2) > 0.10).sum(axis=1)
        cobertos += (real <= limite).sum()
        previstos += len(real)
    return erro / total, erro_da_media / total, cobertos / previstos


def intervalo(ganhos: np.ndarray, semente: int) -> tuple[float, float]:
    """95% por reamostragem dos produtos."""
    rng = np.random.default_rng([semente, 3])
    somas = rng.choice(ganhos, (2000, len(ganhos))).sum(axis=1)
    return tuple(np.percentile(somas, [2.5, 97.5]))


def dinheiro(valor: float) -> str:
    return f"{valor:,.0f}".replace(",", ".")


def relatorio(avaliacoes: list[Avaliacao], folga: float, semente: int) -> str:
    linhas = [
        f"# Backtest de reposição: {avaliacoes[0].dados.nome}",
        "",
        f"{len(avaliacoes)} loja(s) de {len(avaliacoes[0].dados.preco)} produtos. Teste nos "
        f"últimos {TESTE} dias; parâmetros escolhidos nos {VALIDACAO} dias anteriores. "
        f"Orçamento semanal: {folga:.0%} da demanda típica.",
        "",
        "| Loja | Política | Parâmetro | Atendimento | Margem perdida | Estoque médio | Lucro |",
        "|---|---|---|---|---|---|---|",
    ]
    for loja, a in enumerate(avaliacoes, 1):
        for nome, r in a.teste.items():
            linhas.append(
                f"| {loja} | {nome} | {a.escolhidos[nome]:g} | {r.atendimento:.1%} | "
                f"{dinheiro(r.margem_perdida)} | {dinheiro(r.estoque_medio.sum())} | "
                f"{dinheiro(r.lucro_por_produto.sum())} |"
            )
    linhas += [
        "",
        "## A proposta supera a referência?",
        "",
        "| Loja | Diferença de lucro (95%) | Margem perdida com o mesmo estoque: "
        "proposta × referência |",
        "|---|---|---|",
    ]
    for loja, a in enumerate(avaliacoes, 1):
        baixo, alto = intervalo(a.ganho_por_produto, semente)
        lucro = a.teste[REFERENCIA].lucro_por_produto.sum()
        nossa, deles = a.perda_com_o_mesmo_estoque()
        linhas.append(
            f"| {loja} | {a.ganho_por_produto.sum() / lucro:+.1%} "
            f"({baixo / lucro:+.1%} a {alto / lucro:+.1%}) | "
            f"{dinheiro(nossa)} × {dinheiro(deles)} ({nossa / deles - 1:+.0%}) |"
        )
    linhas += [
        "",
        "## Previsão até a próxima chegada",
        "",
        "| Loja | Erro da previsão | Erro da média de 56 dias | Real abaixo do limite de 90% |",
        "|---|---|---|---|",
    ]
    for loja, a in enumerate(avaliacoes, 1):
        erro, media, cobertura = qualidade_da_previsao(a.dados)
        linhas.append(f"| {loja} | {erro:.1%} | {media:.1%} | {cobertura:.1%} |")
    return "\n".join(linhas) + "\n"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    origem = p.add_mutually_exclusive_group(required=True)
    origem.add_argument("--sintetico", action="store_true")
    origem.add_argument("--m5", type=Path, metavar="PASTA")
    p.add_argument("--lojas", nargs="+", default=["CA_1", "TX_1", "WI_1"], help="lojas do M5")
    p.add_argument("--repeticoes", type=int, default=5, help="lojas sintéticas")
    p.add_argument("--produtos", type=int, default=300)
    p.add_argument("--orcamento", type=float, default=1.2)
    p.add_argument("--semente", type=int, default=1)
    p.add_argument("--relatorio", type=Path)
    args = p.parse_args()

    if args.sintetico:
        lojas = [sintetica(args.semente + i, args.produtos) for i in range(args.repeticoes)]
    else:
        lojas = [m5(args.m5, loja, args.semente, args.produtos) for loja in args.lojas]
    texto = relatorio(
        [avaliar(d, args.orcamento, args.semente) for d in lojas], args.orcamento, args.semente
    )
    print(texto)
    if args.relatorio:
        args.relatorio.parent.mkdir(parents=True, exist_ok=True)
        args.relatorio.write_text(texto, encoding="utf-8")


if __name__ == "__main__":
    main()
