# Backtest de reposição: sintética, semente 1

5 loja(s) de 300 produtos. Teste nos últimos 182 dias; parâmetros escolhidos nos 84 dias anteriores. Orçamento semanal: 100% da demanda típica.

| Loja | Política | Parâmetro | Atendimento | Margem perdida | Estoque médio | Lucro |
|---|---|---|---|---|---|---|
| 1 | Ponto de reposição | 4 | 97.6% | 18.047 | 140.427 | 616.346 |
| 1 | Ganho esperado | 0.002 | 97.3% | 17.671 | 137.401 | 617.100 |
| 2 | Ponto de reposição | 3 | 96.7% | 31.098 | 140.630 | 834.235 |
| 2 | Ganho esperado | 0.001 | 97.3% | 25.209 | 160.915 | 837.596 |
| 3 | Ponto de reposição | 4 | 97.7% | 21.128 | 169.444 | 763.439 |
| 3 | Ganho esperado | 0.002 | 97.5% | 19.174 | 174.108 | 764.812 |
| 4 | Ponto de reposição | 4 | 94.0% | 54.051 | 165.611 | 820.458 |
| 4 | Ganho esperado | 0.005 | 95.5% | 38.747 | 144.122 | 838.441 |
| 5 | Ponto de reposição | 4 | 97.8% | 14.853 | 157.155 | 662.343 |
| 5 | Ganho esperado | 0.01 | 97.0% | 18.794 | 149.783 | 659.320 |

## A proposta supera a referência?

| Loja | Diferença de lucro (95%) | Margem perdida com o mesmo estoque: proposta × referência |
|---|---|---|
| 1 | +0.1% (-0.6% a +0.8%) | 17.671 × 17.887 (-1%) |
| 2 | +0.4% (-0.3% a +1.0%) | 25.209 × 26.486 (-5%) |
| 3 | +0.2% (-0.8% a +1.2%) | 19.174 × 23.194 (-17%) |
| 4 | +2.2% (+0.9% a +3.6%) | 38.747 × 48.775 (-21%) |
| 5 | -0.5% (-1.3% a +0.3%) | 18.794 × 17.123 (+10%) |

## Previsão até a próxima chegada

| Loja | Erro da previsão | Erro da média de 56 dias | Real abaixo do limite de 90% |
|---|---|---|---|
| 1 | 26.5% | 27.7% | 95.0% |
| 2 | 28.1% | 29.2% | 94.9% |
| 3 | 27.8% | 29.3% | 95.4% |
| 4 | 26.7% | 27.8% | 94.6% |
| 5 | 29.2% | 30.9% | 95.7% |
