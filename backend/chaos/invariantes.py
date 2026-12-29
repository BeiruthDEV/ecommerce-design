"""Confere banco e gateway, pedido a pedido, depois que o sistema assentou."""

from collections import Counter
from dataclasses import dataclass

import psycopg
from psycopg.rows import dict_row

ATENDIDOS = {"Pago", "Em separacao", "Enviado", "Entregue"}

AUSENTE = {"captures": 0, "amount_cents": 0, "refunded_cents": 0, "status": "ausente"}


@dataclass
class Invariante:
    nome: str
    violacoes: list[str]


def verificar(
    db: psycopg.Connection, cobrancas: list[dict], confirmados: set[int], estoque_inicial: int
) -> list[Invariante]:
    with db.cursor(row_factory=dict_row) as cursor:
        produtos = cursor.execute(
            "SELECT p.id, p.stock, coalesce(sum(m.quantity), 0) AS livro "
            "FROM products p LEFT JOIN stock_movements m ON m.product_id = p.id "
            "GROUP BY p.id ORDER BY p.id"
        ).fetchall()
        vendidas = Counter()
        for linha in cursor.execute(
            "SELECT i.product_id, i.quantity FROM order_items i "
            "JOIN orders o ON o.id = i.order_id WHERE o.status <> 'Cancelado'"
        ):
            vendidas[linha["product_id"]] += linha["quantity"]
        pedidos = cursor.execute(
            "SELECT id, status, payment_status, payment_key, total FROM orders"
        ).fetchall()
        abertas = cursor.execute(
            "SELECT id, kind, order_id FROM outbox WHERE done_at IS NULL"
        ).fetchall()

    por_chave = {c["key"]: c for c in cobrancas}
    chaves = {p["payment_key"] for p in pedidos}
    ids = {p["id"] for p in pedidos}

    dinheiro = []
    for p in pedidos:
        c = por_chave.get(p["payment_key"], AUSENTE)
        total = int(p["total"] * 100)
        retido = c["captures"] * c["amount_cents"] - c["refunded_cents"]
        if retido != (total if p["status"] in ATENDIDOS else 0):
            dinheiro.append(
                f"pedido {p['id']} {p['status']}/{p['payment_status']}: gateway {c['status']}, "
                f"{c['captures']} cobrança(s) de {c['amount_cents']} e "
                f"{c['refunded_cents']} estornados, total {total}"
            )

    return [
        Invariante(
            "Estoque disponível nunca fica negativo",
            [f"produto {p['id']}: {p['stock']}" for p in produtos if p["stock"] < 0],
        ),
        Invariante(
            "Não se vende mais unidades do que existem",
            [
                f"produto {p['id']}: {vendidas[p['id']]} vendidas + {p['stock']} em estoque, "
                f"de {estoque_inicial}"
                for p in produtos
                if vendidas[p["id"]] + p["stock"] != estoque_inicial
            ],
        ),
        Invariante(
            "Nenhum pedido é cobrado duas vezes",
            [f"cobrança {c['key']}: {c['captures']}" for c in cobrancas if c["captures"] > 1]
            + [f"cobrança sem pedido: {c['key']}" for c in cobrancas if c["key"] not in chaves],
        ),
        Invariante("Todo pagamento aprovado termina em pedido atendido ou estorno", dinheiro),
        Invariante(
            "O saldo de cada produto bate com a soma das movimentações",
            [
                f"produto {p['id']}: saldo {p['stock']}, livro {p['livro']}"
                for p in produtos
                if p["stock"] != p["livro"]
            ],
        ),
        Invariante(
            "Nenhum pedido confirmado ao cliente se perdeu",
            [f"pedido {i} sumiu do banco" for i in sorted(confirmados - ids)],
        ),
        Invariante(
            "Nada ficou pela metade",
            [f"pedido {p['id']} ainda Pendente" for p in pedidos if p["status"] == "Pendente"]
            + [f"tarefa {t['kind']} do pedido {t['order_id']}" for t in abertas],
        ),
    ]
