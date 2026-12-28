# Diagnóstico (Fase 0)

Estado do back-end no commit `e01ef69`, antes de qualquer correção. Nada em `backend/app/` foi alterado nesta fase.

> Este documento é um retrato da Fase 0: caminhos, comandos e resultados valem para o commit `a20c47d`. Para rodar a versão atual, veja [`backend/README.md`](../backend/README.md).
>
> **Corrigidas na Fase 1:** 6, N10, N11 e N12. **Na Fase 2:** 1 a 4, N2 a N5, N8 e N9; N3 em parte. **Na Fase 3:** 5, N1, N3 (estorno), N6 e N7. Nenhuma segue aberta.

As seis falhas conhecidas foram confirmadas. Outras doze foram encontradas e reproduzidas; as mais graves são a N1 (cobrança perdida e repetida) e a N2 (compra rejeitada que segura estoque).

## Como reproduzir

Requer Docker e Python 3.11+ (verificado em 3.13). A partir de `backend/`, com o ambiente virtual ativo:

```bash
docker run --rm -d --name ecommerce-test-db -e POSTGRES_USER=ecommerce -e POSTGRES_PASSWORD=ecommerce -e POSTGRES_DB=ecommerce_test -p 5433:5432 postgres:16
```

```bash
pip install -r requirements-dev.txt
```

```bash
TEST_DATABASE_URL=postgresql+psycopg://ecommerce:ecommerce@localhost:5433/ecommerce_test python -m pytest
```

No PowerShell, defina antes `$env:TEST_DATABASE_URL="..."` e rode só `python -m pytest`.

Resultado esperado hoje: **11 falham, 2 passam**. Os 2 que passam (`test_controle.py`) mostram que a montagem dos testes está correta. A suíte apaga todas as tabelas, por isso só aceita bancos com nome terminado em `_test`.

## Falhas conhecidas

| # | Falha | Causa | Resultado observado | Teste |
|---|-------|-------|---------------------|-------|
| 1 | Última unidade vendida duas vezes | `checkout_facade.py:84` valida em Python e `:48` subtrai depois | Duas respostas 201, 2 unidades vendidas de 1, **estoque final 0** | `test_falha_1_*` |
| 2 | Item repetido no carrinho | A validação (`:82-88`) olha cada linha isoladamente | Estoque 8, carrinho 5 + 5: aprovado, estoque **-2** | `test_falha_2_*` |
| 3 | Pagamento recusado não devolve estoque | `:69-72` muda o status e nada mais | Pedido Cancelado, estoque foi de 10 para 2 | `test_falha_3_*` |
| 4a | Rota de status sem autenticação | `order_routes.py:21` | Anônimo marcou o próprio Pix como Pago | `test_falha_4a_*` |
| 4b | Qualquer transição é aceita | `order_service.py:34-42` | Cancelado → Pago → Pendente → Entregue → Pendente, tudo 200 | `test_falha_4b_*` |
| 5 | Pix e boleto seguram estoque para sempre | Não existe expiração | Após 30 dias, a unidade continua indisponível | `test_falha_5_*` |
| 6 | Dinheiro em float | Colunas `Float` e `int(total * 100)` em `pix_payment.py:9` e `boleto_payment.py:9` | Total 569,80 gera cobrança de **569,79** | `test_falha_6_*` |

### A falha 1 é uma atualização perdida, não um estoque negativo

O ORM não envia `stock = stock - 1`. Ele calcula em Python e envia o valor pronto:

```text
comprador A: SELECT stock -> 1
comprador B: SELECT stock -> 1
comprador A: UPDATE products SET stock = 0
comprador B: UPDATE products SET stock = 0   (apaga a baixa de A)
```

O estoque termina em 0, um valor que parece correto. Duas consequências:

- **`CHECK (stock >= 0)` sozinho não resolve.** Testado: com a restrição, a falha 1 continua, porque nenhum valor fica negativo. A restrição só barra a falha 2, e com erro 500. Vale como última defesa, não como correção.
- **Olhar só o estoque não detecta a falha.** É preciso comparar com o que foi vendido. Essa é a justificativa do livro de movimentações da Fase 2.

### Float na prática

De 1.200.000 valores entre R$ 0,01 e R$ 12.000,00, `int(valor * 100)` perde um centavo em 73.396 (6,1%). O Teclado Mecânico do próprio seed, com frete, é um deles. Além disso, subtotal, desconto e total são arredondados separadamente e nem sempre fecham: em 200.000 carrinhos aleatórios, 7.203 tinham 1 centavo de diferença. `Decimal` não resolve isso sozinho; é preciso definir uma regra única de arredondamento.

## Outras falhas encontradas

Todas foram reproduzidas: N5, N9 e N12 por HTTP com o app em SQLite, as demais contra PostgreSQL. Na N1, a queda foi simulada por uma exceção logo após a cobrança; derrubar o processo de verdade fica para a Fase 4. Os testes definitivos entram na fase que corrige cada uma.

| # | Gravidade | Falha | Resultado observado | Fase |
|---|-----------|-------|---------------------|------|
| N1 | Crítica | Se o processo cai entre a cobrança (`checkout_facade.py:63`) e o commit (`:66`), a cobrança se perde. Sem chave de idempotência, a nova tentativa cobra de novo | 2 cobranças, 2 pedidos, ambos "Pagamento ainda nao processado" | 3 |
| N2 | Crítica | A forma de pagamento só é validada (`:62`) depois do commit do pedido e da baixa (`:59`) | `"bitcoin"` retorna 400, mas o pedido existe e o estoque foi de 1 para 0 | 2 |
| N3 | Crítica | Cancelar pela rota não devolve estoque nem estorna | Pedido pago vira Cancelado, estoque segue 0, nenhum registro de estorno | 2 e 3 |
| N4 | Crítica | Duas mudanças de status simultâneas são ambas aceitas | "Enviar" e "Cancelar" juntos: pedido **Enviado** com pagamento **cancelado** | 2 |
| N5 | Alta | `GET /orders`, `/orders/{id}` e `/notifications` são públicos | Nome, e-mail e endereço de todos os clientes para qualquer anônimo (LGPD) | 2 |
| N6 | Alta | Erro ou timeout do gateway não é tratado | Resposta 500, pedido Pendente e estoque preso | 3 |
| N7 | Alta | Falha na notificação derruba a resposta de uma venda já concluída | Pedido Pago, cliente recebe 500 e tende a comprar de novo | 3 |
| N8 | Média | O preço pode mudar entre o carrinho e o checkout sem aviso | Cliente viu 100, foi cobrado 150 | 2 |
| N9 | Média | `update_status` sobrescreve o resultado do pagamento | `recusado` vira `cancelado` (`order_service.py:41`); a recusa se perde | 2 |
| N10 | Média | O app não sobe em PostgreSQL | `invalid connection option "check_same_thread"` (`database_singleton.py:35`) | 1 |
| N11 | Baixa | IDs acima do limite do banco não são validados | `GET /products/2147483648` retorna 500 no PostgreSQL | 1 |
| N12 | Baixa | Validação fraca | Nome e endereço só com espaços são aceitos | 1 |

Observado na leitura, sem teste próprio: listagens sem paginação, `created_at` sem fuso horário, `backend/.env` versionado (contém só o caminho do SQLite, nenhum segredo) e notificação criada para "Pendente → Pendente".

## O que já está certo

- **Preço congelado:** `order_items` já guarda `unit_price` e `product_name`. O que falta é o tipo `Numeric` e a N8.
- **Deadlock não ocorre hoje:** o SQLAlchemy ordena os `UPDATE` por chave primária. **Mas a Fase 2 pode introduzi-lo:** baixas atômicas na ordem do carrinho, com um cliente em (A, B) e outro em (B, A), geraram `DeadlockDetected` no experimento. A correção precisa ordenar os produtos por id.

## Padrões de projeto: o que sai e o que fica

| Padrão | Avaliação |
|--------|-----------|
| Strategy (pagamento) | Fica, como interface do gateway. O README diz que ela troca desconto e frete, mas não é o que o código faz |
| Singleton | Sai. Um módulo Python já é carregado uma única vez |
| Factory | Vira um dicionário |
| Observer | Sai. A lista de observadores é fixa e montada a cada chamada; a outbox da Fase 3 ocupa esse papel |
| Facade e controllers | Os controllers só repassam a chamada. O checkout vira um serviço comum |

## Os testes provam o que dizem?

- **Falham pelo motivo certo.** Com correções provisórias numa cópia descartável, todos passaram. O 4b só passou com a autenticação liberada: ele exige 409, para que um 401 não o deixe verde sem avaliar a transição.
- **Não dependem da solução.** A falha 1 passou tanto com `SELECT ... FOR UPDATE` quanto com `UPDATE` condicional.
- **A corrida é determinística.** Uma barreira segura os dois compradores até ambos lerem o estoque. Falhou em 30 de 30 execuções.

Limitações:

- A falha 5 simula o tempo recuando `created_at`. Se a Fase 3 usar uma coluna de expiração ou uma tarefa periódica, o auxiliar `envelhecer_pedidos` terá de acompanhar; a asserção não muda.
- Os códigos 401 e 409 são decisões propostas aqui, ainda não um contrato publicado.

## Conflitos no plano das fases

1. **Falha 5 e Fase 2.** O critério da Fase 2 pede as falhas 1 a 6 corrigidas, mas a expiração de reserva só existe na Fase 3. Proposta: a Fase 2 fecha 1 a 4 e 6; a 5 fecha na Fase 3.
2. **CI na Fase 1.** Com as falhas 1 a 5 ainda abertas, o CI nasce vermelho. Proposta: dois jobs, um obrigatório com o que já deve passar e outro, visível e não bloqueante, com as falhas abertas. Cada correção move o teste para o obrigatório, sem `skip` nem `xfail`.
3. **Front-end atual.** Exigir autenticação em `/orders`, `/notifications` e na rota de status quebra a aba Pedidos até ele ser refeito. Será registrado em `docs/api-changes.md`.
