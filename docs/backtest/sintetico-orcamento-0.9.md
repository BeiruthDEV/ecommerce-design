# Backtest de reposição: sintética, semente 1

5 loja(s) de 300 produtos. Teste nos últimos 182 dias; parâmetros escolhidos nos 84 dias anteriores. Orçamento semanal: 90% da demanda típica.

| Loja | Política | Parâmetro | Atendimento | Margem perdida | Estoque médio | Lucro |
|---|---|---|---|---|---|---|
| 1 | Ponto de reposição | 2.5 | 92.5% | 51.399 | 89.620 | 589.327 |
| 1 | Ganho esperado | 0.02 | 93.5% | 40.205 | 82.801 | 601.372 |
| 2 | Ponto de reposição | 2.5 | 89.2% | 98.640 | 101.996 | 771.510 |
| 2 | Ganho esperado | 0.02 | 91.3% | 76.346 | 92.932 | 794.933 |
| 3 | Ponto de reposição | 2.5 | 91.0% | 81.020 | 107.249 | 711.300 |
| 3 | Ganho esperado | 0.02 | 92.8% | 56.473 | 102.157 | 736.482 |
| 4 | Ponto de reposição | 3 | 85.5% | 128.015 | 123.055 | 751.799 |
| 4 | Ganho esperado | 0.001 | 88.6% | 96.456 | 87.727 | 787.761 |
| 5 | Ponto de reposição | 2.5 | 94.7% | 36.823 | 106.180 | 646.727 |
| 5 | Ganho esperado | 0.01 | 95.0% | 29.707 | 113.242 | 652.963 |

## A proposta supera a referência?

| Loja | Diferença de lucro (95%) | Margem perdida com o mesmo estoque: proposta × referência |
|---|---|---|
| 1 | +2.0% (+0.8% a +3.3%) | 40.205 × 54.383 (-26%) |
| 2 | +3.0% (+0.7% a +5.4%) | 76.346 × 103.520 (-26%) |
| 3 | +3.5% (+1.6% a +6.2%) | 56.473 × 83.156 (-32%) |
| 4 | +4.8% (+2.7% a +7.3%) | 96.456 × 133.166 (-28%) |
| 5 | +1.0% (-0.3% a +2.7%) | 29.707 × 35.134 (-15%) |

## Previsão até a próxima chegada

| Loja | Erro da previsão | Erro da média de 56 dias | Real abaixo do limite de 90% |
|---|---|---|---|
| 1 | 26.5% | 27.7% | 95.0% |
| 2 | 28.1% | 29.2% | 94.9% |
| 3 | 27.8% | 29.3% | 95.4% |
| 4 | 26.7% | 27.8% | 94.6% |
| 5 | 29.2% | 30.9% | 95.7% |
