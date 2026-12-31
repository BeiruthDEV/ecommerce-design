# Backtest de reposição: sintética, semente 1

5 loja(s) de 300 produtos. Teste nos últimos 182 dias; parâmetros escolhidos nos 84 dias anteriores. Orçamento semanal: 120% da demanda típica.

| Loja | Política | Parâmetro | Atendimento | Margem perdida | Estoque médio | Lucro |
|---|---|---|---|---|---|---|
| 1 | Ponto de reposição | 4 | 98.9% | 8.392 | 160.980 | 623.439 |
| 1 | Ganho esperado | 0.01 | 97.5% | 16.408 | 135.126 | 618.646 |
| 2 | Ponto de reposição | 4 | 98.8% | 11.456 | 185.830 | 848.243 |
| 2 | Ganho esperado | 0.01 | 97.4% | 24.971 | 164.808 | 837.349 |
| 3 | Ponto de reposição | 4 | 98.5% | 14.059 | 195.389 | 767.274 |
| 3 | Ganho esperado | 0.01 | 97.6% | 19.545 | 178.650 | 763.875 |
| 4 | Ponto de reposição | 5 | 99.0% | 7.394 | 263.257 | 854.943 |
| 4 | Ganho esperado | 0.002 | 98.4% | 11.876 | 260.620 | 850.790 |
| 5 | Ponto de reposição | 5 | 98.6% | 9.270 | 194.077 | 663.323 |
| 5 | Ganho esperado | 0.005 | 97.9% | 13.122 | 186.555 | 660.409 |

## A proposta supera a referência?

| Loja | Diferença de lucro (95%) | Margem perdida com o mesmo estoque: proposta × referência |
|---|---|---|
| 1 | -0.8% (-1.4% a -0.2%) | 16.408 × 14.384 (+14%) |
| 2 | -1.3% (-2.4% a -0.5%) | 24.971 × 18.215 (+37%) |
| 3 | -0.4% (-1.2% a +0.3%) | 19.545 × 18.634 (+5%) |
| 4 | -0.5% (-0.9% a -0.1%) | 11.876 × 7.708 (+54%) |
| 5 | -0.4% (-1.2% a +0.2%) | 13.122 × 10.341 (+27%) |

## Previsão até a próxima chegada

| Loja | Erro da previsão | Erro da média de 56 dias | Real abaixo do limite de 90% |
|---|---|---|---|
| 1 | 26.5% | 27.7% | 95.0% |
| 2 | 28.1% | 29.2% | 94.9% |
| 3 | 27.8% | 29.3% | 95.4% |
| 4 | 26.7% | 27.8% | 94.6% |
| 5 | 29.2% | 30.9% | 95.7% |
