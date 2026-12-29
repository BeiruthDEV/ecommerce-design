# Caos e carga: semente 42

**Todos os invariantes mantidos.** 1000 compradores em 30 s, 100 unidades em 5 produtos, reserva de 12 s. Executado em 2026-12-29 02:33 UTC.

```bash
python -m chaos.run --semente 42 --compradores 1000 --unidades 100 --produtos 5 --duracao 30 --reserva 12 --quedas 6
```

## Invariantes

| Invariante | Resultado |
|---|---|
| Estoque disponível nunca fica negativo | mantido |
| Não se vende mais unidades do que existem | mantido |
| Nenhum pedido é cobrado duas vezes | mantido |
| Todo pagamento aprovado termina em pedido atendido ou estorno | mantido |
| O saldo de cada produto bate com a soma das movimentações | mantido |
| Nenhum pedido confirmado ao cliente se perdeu | mantido |
| Nada ficou pela metade | mantido |

## Pedidos

| Status | Pagamento | Pedidos | Unidades |
|---|---|---|---|
| Cancelado | cancelado | 36 | 54 |
| Cancelado | estornado | 5 | 5 |
| Cancelado | recusado | 2 | 2 |
| Pago | aprovado | 61 | 98 |

## Respostas da API

Códigos HTTP e erros de conexão, somando as novas tentativas dos clientes.

| Resposta | Quantidade |
|---|---|
| 200 | 50 |
| 201 | 98 |
| 400 | 2487 |
| 500 | 1 |
| 503 | 207 |
| ConnectError | 1483 |
| ReadError | 556 |
| RemoteProtocolError | 7 |

Latência das respostas: p50 12 ms, p95 1767 ms, p99 2089 ms, máximo 2894 ms.

## Pix e boletos que o cliente tentou pagar

| Resultado | Quantidade |
|---|---|
| cobranca_ja_encerrada | 2 |
| pago | 23 |
| sem_codigo | 7 |

## Quedas

- 2.4 s: `api` morto, religado aos 6.1 s
- 7.3 s: `db` morto, religado aos 8.4 s
- 13.0 s: `worker` morto, religado aos 17.2 s
- 17.7 s: `api` morto, religado aos 21.9 s
- 22.1 s: `worker` morto, religado aos 25.8 s
- 28.0 s: `db` morto, religado aos 29.1 s

Depois do último comprador, o sistema levou 11 s para assentar.
