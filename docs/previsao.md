# Previsão e reposição

**Resultado: a proposta não supera a referência em geral.** Ela ganha quando o orçamento é apertado, empata quando ele é justo e perde quando sobra dinheiro. E isso foi medido com demanda **sintética**: falta repetir com vendas reais.

## As duas políticas

As duas decidem uma vez por semana, com o mesmo orçamento, lote mínimo e prazo.

- **Ponto de reposição (referência):** venda média dos últimos 56 dias até a próxima chegada, mais uma folga proporcional à variação. Se o dinheiro não dá, atende primeiro quem vai zerar antes.
- **Ganho esperado (proposta):** prevê a demanda pela venda recente e pelo dia da semana, com uma incerteza medida nos próprios erros passados. Depois compra lote a lote, sempre o de maior lucro esperado por real, até acabar o orçamento.

## Resultado com dados sintéticos

Cinco lojas de 300 produtos, 26 semanas de teste. Diferença da proposta em relação à referência:

| Orçamento semanal | Lucro, por loja | Margem perdida por falta, com o mesmo estoque parado |
|---|---|---|
| 90% da demanda típica | +1,0% a +4,8% | 15% a 32% menor |
| 100% | −0,5% a +2,2% | de 21% menor a 10% maior |
| 120% | −1,3% a −0,4% | 5% a 54% **maior** |

Tabelas completas, com intervalos de confiança: [90%](backtest/sintetico-orcamento-0.9.md), [100%](backtest/sintetico-orcamento-1.0.md), [120%](backtest/sintetico-orcamento-1.2.md).

**Por que isso acontece (hipótese, não testada).** Com pouco dinheiro, importa em qual produto gastar, e a proposta escolhe pelo lucro. Com dinheiro sobrando, importa só ter folga. A proposta olha até a próxima chegada e desconhece os atrasos do fornecedor; a referência compensa com uma folga maior.

A previsão errou de 1 a 2 pontos a menos que a média simples. O limite que deveria cobrir 90% dos casos cobriu 95%: ela é cautelosa demais.

## Como o vazamento é evitado

- A política recebe só os dias anteriores à decisão. Um teste muda toda a demanda futura e confere que nenhuma decisão passada muda.
- Durante a simulação ela vê as vendas que conseguiu fazer, não a demanda. Dias sem estoque são ignorados, e não lidos como "ninguém quis".
- Os parâmetros são escolhidos nas 12 semanas de validação; o teste vem depois. Ampliei as grades uma vez, depois de ver o primeiro resultado, porque a referência escolhia o maior valor disponível. Isso favoreceu a referência, não a proposta.
- No M5, o preço é o da primeira semana e os produtos são sorteados, nunca escolhidos por venderem mais.

## Rodar com vendas reais (M5)

O M5 traz 5 anos de vendas diárias do Walmart, com muitos produtos de venda baixa e irregular, como os de uma loja de verdade. Ele não tem estoque nem fornecedor: prazo, lote e custo são simulados, e venda é tratada como demanda.

1. Entre no Kaggle, aceite as regras da competição **M5 Forecasting - Accuracy** e baixe os dados.
2. Deixe estes dois arquivos em `backend/data/m5/` (a pasta é ignorada pelo git): `sales_train_evaluation.csv` e `sell_prices.csv`.
3. A partir de `backend/`:

```bash
python -m backtest.run --m5 data/m5 --orcamento 0.9 --relatorio ../docs/backtest/m5-orcamento-0.9.md
```

Repita com `1.0` e `1.2`. O leitor só foi testado com arquivos pequenos no mesmo formato, porque o Kaggle não é acessível de onde este código foi escrito.

Para repetir o resultado sintético:

```bash
python -m backtest.run --sintetico --orcamento 0.9
```

## Limitações

- Eu escrevi o gerador sintético: ele tem os padrões que imaginei, não os que existem.
- As promoções não são informadas à previsão, que só percebe o pico depois.
- O orçamento não acumula de uma semana para outra.
- Os parâmetros da API vieram dos dados sintéticos e precisam ser refeitos com dados reais.
