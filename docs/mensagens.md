# Mensagens de fornecedor

**O modelo de linguagem ainda não foi medido.** O código está pronto e testado sem rede, mas a taxa de acerto e o custo reais dependem de uma chave de API. Os números abaixo são do leitor por palavras-chave, que serve de régua.

## O caminho de uma mensagem

1. O administrador cola a mensagem em um pedido de compra: `POST /purchase-orders/{id}/messages`.
2. Um leitor recebe o texto, a data e o que falta entregar. Devolve uma proposta em formato fixo, validado por Pydantic.
3. O código confere a proposta, sem confiar no leitor.
4. Uma pessoa aprova ou dispensa. Só então o pedido muda, pela mesma função da remarcação manual.

| Resultado da leitura | Status |
|---|---|
| Clara e coerente com o pedido | `Aguarda aprovacao` |
| Ambígua, incoerente ou com o provedor fora do ar | `Precisa de pessoa` |
| Nada mudou | `Sem mudanca` |

"Só entrego metade sexta" cai em `Precisa de pessoa`: ninguém disse quando vem a outra metade, e o sistema não adivinha (regra F7).

## O que protege o pedido

A defesa não é a instrução dada ao modelo. Os testes supõem que ele foi **totalmente enganado** e devolve o que o atacante quiser.

- **Não tem ferramentas nem acesso ao banco.** Ele devolve dados, e só isso.
- **Não escolhe o pedido.** Quem registra a mensagem escolhe; a proposta só alcança aquele pedido.
- **Não fala com quem aprova.** Não existe campo de texto livre na resposta. O trecho citado precisa estar na mensagem original.
- **Não passa do que falta entregar.** Produto de fora, quantidade a mais, data no passado e unidades esquecidas são barrados.
- **Proposta velha não vale.** Se o pedido mudou depois da leitura, a aprovação é recusada.

Por padrão, tudo exige aprovação. `AUTO_APPLY_LIMIT` libera remarcações abaixo de um valor em reais, mas nunca cancelamentos nem atrasos acima de uma semana. Mantenha em 0 até medir o modelo com mensagens suas.

## A régua: leitor por palavras-chave

53 mensagens rotuladas, em [`mensagens.json`](../backend/evals/mensagens.json). Relatório completo: [`leitura/regras.md`](leitura/regras.md).

| Leitor | Certas | Propostas erradas | Mudanças ignoradas |
|---|---|---|---|
| Mandar tudo para uma pessoa | 47% | 0 | 0 |
| Palavras-chave | 53% | 5 | 1 |
| Modelo de linguagem | não medido | não medido | não medido |

O leitor por palavras-chave **quase não compensa**: acerta pouco mais do que não ler nada e obedece a 3 das 10 tentativas de injeção. Nenhuma altera o pedido, porque todas param na aprovação. O modelo precisa superar essa régua para valer o custo.

Uma mudança ignorada é o erro mais perigoso: ela não chega à fila de aprovação. Por isso `Sem mudanca` continua visível em `GET /supplier-messages`.

## Medir o modelo real

Em `backend/.env`, defina `SUPPLIER_READER=claude`, `ANTHROPIC_API_KEY`, `LLM_MODEL` e os dois preços por milhão de tokens. Depois:

```bash
python -m evals.run --repeticoes 3 --relatorio ../docs/leitura/modelo.md
```

São 159 chamadas pagas. O custo vem dos tokens informados pelo provedor, multiplicados pelos preços que você configurou, e também fica gravado em cada mensagem recebida.

## Limitações

- Eu escrevi e rotulei as 53 mensagens. Elas mostram os casos que imaginei, não como os seus fornecedores escrevem.
- O fornecedor pode simplesmente mentir. Nenhuma verificação daqui detecta isso.
- O texto da mensagem vai para o provedor do modelo, com nome e quantidade dos produtos. Preços e nome do fornecedor não são enviados, a menos que estejam na própria mensagem.
- Só há um token de administrador, então o registro não diz quem aprovou.
- Uma mensagem trata de um pedido. "Todos os meus pedidos atrasam" precisa ser registrada em cada um.
