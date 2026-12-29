# Caos e carga: semente 42

**Todos os invariantes mantidos.** 1000 compradores em 30 s, 100 unidades em 5 produtos, reserva de 12 s. Executado em 2026-12-28 22:13 UTC.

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
| Cancelado | cancelado | 17 | 25 |
| Cancelado | estornado | 6 | 9 |
| Cancelado | recusado | 3 | 6 |
| Pago | aprovado | 62 | 100 |

## Respostas da API

Códigos HTTP e erros de conexão, somando as novas tentativas dos clientes.

| Resposta | Quantidade |
|---|---|
| 200 | 38 |
| 201 | 84 |
| 400 | 2627 |
| 503 | 215 |
| ConnectError | 1418 |
| ReadError | 495 |
| RemoteProtocolError | 5 |

Latência das respostas: p50 9 ms, p95 1595 ms, p99 2018 ms, máximo 2403 ms.

## Pix e boletos que o cliente tentou pagar

| Resultado | Quantidade |
|---|---|
| cobranca_ja_encerrada | 2 |
| pago | 21 |
| sem_codigo | 3 |

## Quedas

- 2.3 s: `api` morto, religado aos 6.0 s
- 7.3 s: `db` morto, religado aos 8.3 s
- 12.9 s: `worker` morto, religado aos 17.1 s
- 17.6 s: `api` morto, religado aos 21.8 s
- 21.9 s: `worker` morto, religado aos 25.6 s
- 28.0 s: `db` morto, religado aos 29.0 s

Depois do último comprador, o sistema levou 0 s para assentar.
