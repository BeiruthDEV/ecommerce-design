# Regras do depósito

O que o sistema faz quando o mundo físico não segue o plano. Cada regra tem um teste que cita o seu código, em `backend/tests/test_deposito.py` (C, S, D) ou `backend/tests/test_compras.py` (F).

## Contagem física

`POST /products/{id}/counts` com tudo o que foi encontrado **no prédio**: prateleira, caixas em separação e itens a recolocar.

| | Regra |
|---|-------|
| C1 | O esperado é o saldo mais o que foi vendido e ainda não saiu. Pedidos enviados não contam. |
| C2 | A diferença entra no livro como `ajuste`, com o motivo informado. |
| C3 | Se a falta atinge unidades já vendidas, pedidos inteiros são cancelados até a conta fechar: primeiro os não pagos, depois as compras mais recentes. O que foi pago é estornado. |
| C4 | Pedidos em separação nunca são cancelados pela contagem. Se só eles sobraram, a resposta é 409 e uma pessoa decide. |
| C5 | O que se grava é a **diferença**, não o valor contado. Uma venda feita durante a contagem continua valendo. |

**Limite:** se uma caixa sair do prédio entre a contagem e o registro, a diferença sai errada. Não despache o produto enquanto ele é contado.

## Cancelamento durante a separação

| | Regra |
|---|-------|
| S1 | O dinheiro é estornado na hora. O saldo não muda: o produto está numa caixa, e vendê-lo de novo seria prometer algo que ninguém recolocou. O pedido fica com `restock_pending`. |
| S2 | `POST /orders/{id}/restock` confirma a volta à prateleira. O avariado é informado e sai como `perda`. |
| S3 | A recolocação vale uma vez. |
| S4 | Despachar e cancelar ao mesmo tempo: um vence, o outro recebe 409. |

## Fornecedor

| | Regra |
|---|-------|
| F1 | Compra feita não é estoque. Só o recebimento aumenta o saldo. |
| F2 | Entrega parcial entra na hora; o restante continua esperado. |
| F3 | A mesma nota fiscal dá entrada uma vez. Repetida com outras quantidades, é recusada. |
| F4 | Recebimento acima do pedido é recusado por inteiro. Se a loja quiser ficar com o excesso, faz outro pedido de compra. |
| F5 | `GET /purchase-orders?late=true` lista o que passou da data. No próprio dia ainda não é atraso; o dia é o de São Paulo, não o do servidor. |
| F6 | Uma entrega pode ser dividida em várias datas. O recebimento abate da mais próxima. |
| F7 | "Só entrego metade" exige dizer se o resto vem depois ou nunca. O sistema não adivinha. |
| F8 | Quando nada mais virá, o pedido fica `Encerrada` e não recebe mais. |

## Devolução do cliente

`POST /orders/{id}/returns`, registrada quando o produto **chegou e foi conferido**.

| | Regra |
|---|-------|
| D1 | Devolver tudo estorna o total, inclusive o frete, e o pedido vira `Devolvido`. |
| D2 | Devolver parte estorna os itens, com o desconto rateado, sem o frete. O pedido continua `Entregue`. |
| D3 | Devolver aos poucos soma exatamente o mesmo que devolver de uma vez. |
| D4 | O protocolo identifica a devolução. Repetir não estorna de novo. |
| D5 | Nunca se devolve mais do que foi comprado. |
| D6 | Prazo a partir da entrega: 7 dias por arrependimento, 90 por defeito. |
| D7 | Só pedido entregue aceita devolução, e `Devolvido` não pode ser escolhido à mão. |
| D8 | Cada estorno tem chave própria no gateway: repetir após uma falha não devolve duas vezes. |

**A confirmar com quem entende de direito do consumidor:** os prazos de D6 e não devolver o frete em D2 são a minha leitura do CDC (arts. 26 e 49), não parecer jurídico. Pedidos entregues antes desta versão não tinham data gravada; para eles, o prazo conta da migração.

## Fora do escopo

Extravio na transportadora, troca por outro produto, vários depósitos e lote com validade.
