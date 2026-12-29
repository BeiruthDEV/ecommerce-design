# Caos e carga: semente 7

**Todos os invariantes mantidos.** 5000 compradores em 60 s, 500 unidades em 5 produtos, reserva de 12 s. Executado em 2026-12-29 02:32 UTC.

```bash
python -m chaos.run --semente 7 --compradores 5000 --unidades 500 --produtos 5 --duracao 60 --reserva 12 --quedas 8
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
| Cancelado | cancelado | 227 | 320 |
| Cancelado | estornado | 117 | 181 |
| Cancelado | recusado | 41 | 56 |
| Pago | aprovado | 334 | 498 |

## Respostas da API

Códigos HTTP e erros de conexão, somando as novas tentativas dos clientes.

| Resposta | Quantidade |
|---|---|
| 200 | 348 |
| 201 | 693 |
| 400 | 9266 |
| 503 | 145 |
| ConnectError | 10651 |
| ReadError | 3168 |
| RemoteProtocolError | 744 |

Latência das respostas: p50 1190 ms, p95 2362 ms, p99 3752 ms, máximo 6097 ms.

## Pix e boletos que o cliente tentou pagar

| Resultado | Quantidade |
|---|---|
| cobranca_ja_encerrada | 23 |
| pago | 188 |
| sem_codigo | 58 |

## Quedas

- 1.9 s: `worker` morto, religado aos 6.7 s
- 11.0 s: `worker` morto, religado aos 14.5 s
- 17.4 s: `api` morto, religado aos 21.1 s
- 27.5 s: `api` morto, religado aos 31.5 s
- 33.1 s: `db` morto, religado aos 35.2 s
- 39.5 s: `worker` morto, religado aos 43.6 s
- 48.7 s: `api` morto, religado aos 52.5 s
- 55.0 s: `worker` morto, religado aos 59.0 s

Depois do último comprador, o sistema levou 12 s para assentar.
