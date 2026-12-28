# Mudanças na API

Registro de toda mudança que afeta um cliente. O contrato completo está em [`openapi.json`](openapi.json), conferido por teste a cada push.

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
