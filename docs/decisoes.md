# Decisões por fase

Para cada fase: o que foi escolhido, o que foi descartado e por quê, e como cada garantia foi testada. As falhas citadas (1 a 6, N1 a N12) estão em [`diagnostico.md`](diagnostico.md).

## Fase 1: base

| Decisão | Alternativa descartada |
|---------|------------------------|
| Só PostgreSQL | Manter SQLite como opção: seriam dois comportamentos de concorrência, e só um testado |
| `Numeric(12, 2)` e `Decimal`; só o desconto é arredondado, o total é soma exata | Centavos inteiros: corretos, mas exigem conversão em toda borda |
| Dinheiro como número no JSON | Texto: quebraria o front-end atual, e nenhuma conta depende do valor lido do JSON |
| Migrações num serviço que roda uma vez | Migrar ao subir a API: duas instâncias migrariam juntas |
| CI com um job obrigatório e outro só com as falhas abertas | `skip` ou `xfail`: esconderiam o que ainda está quebrado |

## Fase 2: estoque e pedido

### Baixa atômica

```sql
UPDATE products SET stock = stock - 2
WHERE id = 7 AND stock - 2 >= 0
RETURNING id, name, price;
```

A condição e a conta ficam no banco. Quem chega em segundo espera a trava da linha, e o PostgreSQL reavalia o `WHERE` com o saldo já atualizado. Nenhuma linha devolvida significa estoque insuficiente. O preço vem do mesmo comando, então é o vigente no instante da baixa.

- **`SELECT ... FOR UPDATE` e conta em Python:** também correto, mas depende de ninguém esquecer o `FOR UPDATE` em um novo caminho.
- **Isolamento `SERIALIZABLE`:** transfere o problema para repetir transações abortadas em todo lugar.
- **`CHECK (stock >= 0)` sozinho:** não detecta a falha 1, em que o saldo termina em 0. Existe como última defesa.

### Deadlock

Um deadlock exige que duas transações peguem as mesmas travas em ordens opostas: uma segura A e quer B, a outra segura B e quer A. Se todas seguem a mesma ordem, a segunda espera a primeira e o ciclo não se forma. A regra vale para o sistema todo:

1. o pedido;
2. os produtos, em ordem crescente de id.

### Livro de movimentações

`record_movement` é o único caminho para mudar `products.stock` e grava saldo e movimento na mesma transação. A soma das quantidades por produto tem de ser igual ao saldo; a suíte confere isso ao fim de todo teste.

A restrição única `(order_id, product_id, kind)` garante no banco que um pedido devolva cada produto no máximo uma vez, mesmo que o código erre.

- **Só o livro, sem coluna de saldo:** cada compra somaria todo o histórico e ainda precisaria de trava.
- **Trigger no banco:** protegeria até de um `UPDATE` manual, mas esconde regra de negócio fora do código.

### Estados do pedido

```text
Pendente ──> Pago ──> Enviado ──> Entregue
    │          │
    └──────────┴──> Cancelado
```

O pedido é travado antes de o estado ser avaliado. Em "enviar" e "cancelar" simultâneos, o segundo lê o estado já alterado e recebe 409. Cancelar um pedido pago marca `estorno_pendente`; a execução do estorno é da Fase 3.

### Acesso administrativo

Token único em `ADMIN_TOKEN`, no cabeçalho `Authorization: Bearer`. **JWT foi descartado por enquanto:** não há cadastro de usuários, e um JWT com um só papel fixo seria mais código para a mesma garantia. Limitação: o token não identifica quem fez a mudança.

### Preço

O pedido já congelava o preço de cada item. Faltava o caso em que o preço muda entre o carrinho e a compra: com `expected_total`, a API responde 409 em vez de cobrar outro valor. O campo é opcional para não quebrar o front-end atual, então **quem não o envia continua exposto**.

### Os testes detectam a remoção de cada proteção?

Cada proteção foi removida de propósito numa cópia do código. Os 8 casos foram detectados: ordem das travas, condição de saldo, trava do pedido, agrupamento de itens, devolução, registro no livro, verificação do token e `expected_total`.
