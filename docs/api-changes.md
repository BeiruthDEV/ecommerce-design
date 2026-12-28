# Mudanças na API

Registro de toda mudança que afeta um cliente. O contrato completo está em [`openapi.json`](openapi.json), conferido por teste a cada push.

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
