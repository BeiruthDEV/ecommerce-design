<div align="center">

# E-commerce

**Back-end de e-commerce que continua correto quando duas pessoas compram a última unidade, o banco cai ou o pagamento demora.**

[![CI](https://github.com/BeiruthDEV/ecommerce-design/actions/workflows/ci.yml/badge.svg)](https://github.com/BeiruthDEV/ecommerce-design/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12+-3776AB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1)
![Licença](https://img.shields.io/badge/Licen%C3%A7a-MIT-blue)

</div>

A primeira versão funcionava com um cliente de cada vez. Este repositório mostra o que quebrava com vários, e o teste que prova cada correção.

## O que quebrava

| Situação | Antes | Agora |
|---|---|---|
| Dois clientes compram a última unidade | Duas vendas, e o estoque terminava em 0, parecendo certo | Uma venda; o outro é avisado |
| O mesmo produto aparece duas vezes no carrinho | Estoque em −2 | Quantidades somadas antes da baixa |
| Cartão recusado | O produto sumia do estoque para sempre | Volta ao estoque |
| Pix ou boleto nunca pago | Segurava a unidade para sempre | A reserva expira |
| O servidor cai logo depois de cobrar | Cliente cobrado duas vezes ao tentar de novo | Mesma cobrança, reconhecida pela chave |
| Qualquer pessoa muda o status do pedido | Um anônimo marcava o próprio Pix como pago | Só o gateway confirma pagamento |
| R$ 569,80 no Pix | Cobrava R$ 569,79 | Valor exato |

São 18 falhas ao todo, com causa e reprodução, em [`docs/diagnostico.md`](docs/diagnostico.md).

## O que nunca pode quebrar

1. O estoque disponível nunca fica negativo.
2. Não se vende mais unidades do que existem.
3. Nenhum pedido é cobrado duas vezes.
4. Todo pagamento aprovado termina em pedido atendido ou estorno.
5. O saldo de cada produto bate com a soma das movimentações.

Um simulador solta os compradores e mata API, worker e banco com `SIGKILL` no meio das compras. No fim, compara o banco com o gateway, pedido a pedido.

| Cenário | Resultado |
|---|---|
| 1.000 compradores, 100 unidades, 6 quedas | Os cinco mantidos |
| 5.000 compradores, 500 unidades, 8 quedas | Os cinco mantidos |
| O mesmo simulador, com a proteção de estoque removida | Reprovado nos 5 produtos |
| O mesmo simulador, com a cobrança repetida após timeout | Reprovado, 16 cobranças sem pedido |

As duas últimas linhas mostram que o simulador sabe reprovar. Relatórios em [`docs/caos`](docs/caos).

## Como funciona

```mermaid
flowchart LR
    Cliente -->|compra| API
    API -->|"pedido, baixa e tarefa<br/>na mesma transação"| DB[(PostgreSQL)]
    Worker -->|executa tarefas| DB
    API -->|cobra| Gateway[Gateway simulado]
    Worker -->|"confere, estorna,<br/>encerra"| Gateway
    Gateway -->|webhook assinado| API
```

- **Baixa de estoque em um só comando.** O banco confere e subtrai de uma vez, então não há intervalo para outro comprador entrar.
- **Tarefa gravada junto com o pedido.** Se a API morre antes de cobrar, o worker encontra a tarefa e termina.
- **Toda cobrança e todo estorno têm chave.** Repetir não cobra de novo.
- **Livro de movimentações.** Cada mudança de saldo tem motivo e origem.

É um monólito modular, sem fila externa nem cache: nenhuma medição mostrou necessidade. As escolhas e o que foi descartado estão em [`docs/decisoes.md`](docs/decisoes.md).

## Além da venda

| Parte | Situação |
|---|---|
| Contagem física, avaria, devolução e estorno parcial | Pronto. Regras em [`docs/regras.md`](docs/regras.md) |
| Compras: entrega parcial, atraso e desistência | Pronto |
| Sugestão de compra com previsão de demanda | Funciona, mas **não supera a regra simples em geral**. Ganha com orçamento apertado e perde com folga. Só medido com dados sintéticos: [`docs/previsao.md`](docs/previsao.md) |
| Leitura de mensagens de fornecedor por modelo de linguagem | Propõe, e uma pessoa aprova. **Acerto e custo do modelo ainda não medidos**: [`docs/mensagens.md`](docs/mensagens.md) |

## Reproduzir

Requer Docker:

```bash
docker compose up --build
```

A API sobe em `http://localhost:8000`, com a documentação em `/docs`. As rotas administrativas pedem `Authorization: Bearer admin-local`.

Com Python 3.12+ e as dependências instaladas ([passo a passo](backend/README.md)), a partir de `backend/`:

| Comando | O que faz |
|---|---|
| `python -m pytest` | Todos os testes, em PostgreSQL real |
| `python -m chaos.run --semente 42` | Compradores e quedas; 1 a 3 minutos |
| `python -m backtest.run --sintetico` | Compara as políticas de compra |
| `python -m evals.run` | Taxa de acerto do leitor de mensagens |

Os testes e o simulador rodam no GitHub Actions a cada push.

## Limitações

- **O gateway de pagamento é simulado.** Um real precisa aceitar chave de idempotência e estorno parcial com chave.
- **As latências medidas não preveem produção.** Compradores, API e banco dividiram a mesma máquina de 4 CPUs.
- **Há um único token administrativo.** O sistema não sabe qual pessoa fez cada ação.
- **O front-end ainda não acompanha a API.** A compra funciona, mas a aba Pedidos recebe 401. O que mudar está em [`docs/api-changes.md`](docs/api-changes.md).
- **Os prazos de devolução não passaram por revisão jurídica.**
- **Não há deploy.**

## Origem

Nasceu como trabalho da disciplina de Arquitetura e Projeto de Software, no curso de Engenharia de Software da Universidade de Vassouras.

Licença MIT. [BeiruthDEV](https://github.com/BeiruthDEV) · [LinkedIn](https://www.linkedin.com/in/matheusbeiruth)
