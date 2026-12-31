# Mudanças na API

Registro de toda mudança que afeta um cliente. O contrato completo está em [`openapi.json`](openapi.json), conferido por teste a cada push.

## O que a loja precisa mudar

O front-end novo foi feito para a API antiga. Conferido no navegador, com uma compra em cada forma de pagamento: as três funcionam. O que falta:

| Onde | O que acontece com a API nova |
|------|-------------------------------|
| Aba Pedidos: `GET /orders`, `GET /notifications` e mudança de status | 401. São rotas administrativas e precisam de `Authorization: Bearer` |
| Seletor de status | Oferece `Pago`, que retorna 409, e não conhece `Em separacao` nem `Devolvido` |
| Depois da compra | A tela avisa "não deu para atualizar as listas", e o pedido some ao recarregar a página, por causa do 401 acima |
| Seletor, pedido cancelado | Oferece voltar para outro status, mas cancelado é definitivo: 409 |
| `frontend/src/lib/pricing.ts` | Dois comentários citam arquivos que não existem mais |
| Checkout, falha de rede | Não envia `Idempotency-Key`: tentar de novo pode criar outro pedido |

O token administrativo **não pode ir no código do front-end**, porque qualquer visitante o leria. O cliente passa a usar `GET /tracking`, descrito a seguir; a administração precisa de uma tela com login.

## Acompanhamento do pedido

| Onde | Antes | Agora |
|------|-------|-------|
| `POST /checkout` | — | A resposta traz `tracking_code`. Guarde-o: não há como pedi-lo depois |
| `GET /tracking` (nova, pública) | — | Mostra o pedido do código enviado no cabeçalho `Tracking-Code`, sem nome, e-mail nem endereço |

Código desconhecido retorna 404; ausente ou malformado, 422. Um pedido por chamada. Nada mudou nas rotas administrativas.

## Fase 7

Só rotas novas, administrativas: `POST /purchase-orders/{id}/messages`, `GET /supplier-messages?status=`, `POST /supplier-messages/{id}/approve` e `POST /supplier-messages/{id}/dismiss`. Registrar uma mensagem pode levar vários segundos com o modelo de linguagem ligado.

## Fase 6

Só rotas novas, administrativas: `PUT /products/{id}/supply-terms` (fornecedor, prazo, lote e custo) e `GET /replenishment/suggestions?budget=&policy=` (o que comprar hoje; não cria a compra).

## Fase 5

| Onde | Antes | Agora |
|------|-------|-------|
| `status` do pedido | 5 valores | Mais `Em separacao` e `Devolvido`. Um cliente que trata os valores um a um precisa conhecê-los |
| `PATCH /orders/{id}/status` | Pago → Enviado ou Cancelado | Também Pago → Em separacao → Enviado ou Cancelado. `Devolvido` retorna 409: use `/returns` |
| Pedido, campos novos `delivered_at`, `restock_pending` e `refunds` | Não existiam | Data da entrega, itens a recolocar e lista de estornos |
| Devolução parcial | Não existia | `payment_status` continua `aprovado`; o valor devolvido está em `refunds` |

Rotas novas, todas administrativas: `POST /products/{id}/counts`, `POST /orders/{id}/restock`, `POST /orders/{id}/returns`, `GET` e `POST /suppliers`, `GET` e `POST /purchase-orders`, `GET /purchase-orders/{id}`, `POST /purchase-orders/{id}/receipts`, `PUT /purchase-orders/{id}/schedule`.

## Fase 4

| Onde | Antes | Agora |
|------|-------|-------|
| Qualquer rota, com o banco indisponível | 500 | 503, com cabeçalho `Retry-After: 1` |
| Qualquer rota, com a API sobrecarregada | Sem resposta | 503, com cabeçalho `Retry-After: 1`, depois de até 5 s |

Um 503 no `POST /checkout` **não diz se a compra foi gravada**. Repita com a mesma `Idempotency-Key`; sem ela, a repetição pode criar outro pedido.

## Fase 3

| Onde | Antes | Agora |
|------|-------|-------|
| `POST /checkout`, cabeçalho `Idempotency-Key` (opcional, 8 a 100 caracteres) | Não existia | Repetir a chave devolve o mesmo pedido, no estado atual, com 200 em vez de 201. A mesma chave com outra compra retorna 422 |
| `POST /checkout`, gateway sem resposta | 500, com o pedido criado | 201 com `status: "Pendente"`; o pagamento é resolvido depois |
| Pedido, campo novo `reserved_until` | Não existia | Até quando o estoque fica reservado |
| Pedido `Pendente` | Ficava assim para sempre | Passa a `Cancelado` se não for pago até `reserved_until` |
| `payment_status` | | Também `estornado` |
| `payment_method` na resposta | Repetia o texto enviado | Sempre `cartao`, `pix` ou `boleto` |
| `created_at` | Sem fuso (`...T12:00:00`) | Com fuso (`...T12:00:00Z`). Antes, o navegador lia UTC como hora local |
| `PATCH /orders/{id}/status` com `Pago` | Permitido ao administrador | 409: só o gateway confirma pagamento |
| `GET /notifications` | Aviso criado na hora da mudança; texto do painel "agora esta com status X" | Criado pelo worker, em geral em até 1 s; texto "mudou de X para Y" |
| `POST /webhooks/payments` | Não existia | Uso exclusivo do gateway, com assinatura em `X-Signature` |

**Recomendado ao novo front-end:** gerar uma `Idempotency-Key` ao abrir o checkout e reenviá-la em toda nova tentativa. Enviar também `expected_total`.

## Fase 2

**Quebra o front-end atual:** a aba Pedidos e o painel de notificações passam a receber 401.

| Onde | Antes | Agora |
|------|-------|-------|
| `GET /orders`, `GET /orders/{id}`, `PATCH /orders/{id}/status`, `GET /notifications` | Públicas | Exigem `Authorization: Bearer <ADMIN_TOKEN>`; sem ele, 401 |
| `PATCH /orders/{id}/status` | Aceitava qualquer transição | Só Pendente → Pago ou Cancelado, Pago → Enviado ou Cancelado, Enviado → Entregue. As demais, inclusive repetir o status atual, retornam 409 |
| `POST /checkout`, campo novo `expected_total` (opcional) | Não existia | Se enviado e diferente do total atual, retorna 409 e nada é cobrado |
| `POST /checkout`, item repetido | Uma linha por repetição | Uma linha por produto, com as quantidades somadas |
| `payment_status` | `pendente`, `aprovado`, `cancelado` | Também `recusado` (cartão negado) e `estorno_pendente` (pedido pago e cancelado) |

O token administrativo não deve ir para o navegador de um cliente. O novo front-end precisa separar a loja da área administrativa.

## Fase 1

Rotas, campos e tipos de resposta não mudaram. Valores em dinheiro continuam sendo números no JSON.

| Onde | Antes | Agora |
|------|-------|-------|
| `POST /checkout`, com desconto | `total` podia diferir em 1 centavo de `subtotal + shipping - discount` | Sempre fecha. Meio centavo de desconto arredonda para cima |
| Código Pix e linha do boleto | Podiam vir com 1 centavo a menos que `total` | Valor igual a `total` |
| `customer_name`, `address` | Só espaços era aceito (201) | Espaços das pontas são removidos; em branco retorna 422 |
| `customer_email` | Sem limite próprio | Mais de 180 caracteres retorna 422 |
| `payment_method` vazio ou com mais de 40 caracteres | 400 | 422 |
| Texto com o caractere NUL | Aceito em nome e endereço | 422 |
| IDs acima de 2147483647 | 500 | 422 |
| IDs zero ou negativos | 404 | 422 |

**Atenção no cliente:** nos erros 422, `detail` é uma lista de objetos (`loc`, `msg`, `type`); nos 400 e 404, é um texto. O front-end atual espera sempre texto e mostra `[object Object]` no 422. Já era assim, mas agora há mais casos de 422.
