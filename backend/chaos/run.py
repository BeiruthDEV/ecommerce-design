"""Carga com falhas: python -m chaos.run --semente 42

Sobe um ambiente isolado, solta os compradores, derruba API, worker e banco no meio,
espera tudo assentar e compara banco e gateway. Sai com código 1 se algo não bater.
"""

import argparse
import asyncio
import random
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
import psycopg

from chaos.ambiente import API, BANCO, GATEWAY, Ambiente
from chaos.compradores import REQUISICOES_SIMULTANEAS, Comprador, Resultado
from chaos.invariantes import Invariante, verificar

FALHAS_DO_GATEWAY = {
    "latency_ms": [20, 200],
    "hang_ms": 1500,  # acima do limite de 1 s da aplicação
    "p_error": 0.10,
    "p_lose_request": 0.05,
    "p_lose_response": 0.05,
    "p_refuse": 0.10,
    "p_webhook_lost": 0.20,
    "p_webhook_duplicated": 0.30,
    "webhook_delay_ms": [0, 3000],
    "webhook_url": "http://api:8000/webhooks/payments",
}


def argumentos() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--semente", type=int, default=42)
    p.add_argument("--compradores", type=int, default=1000)
    p.add_argument("--unidades", type=int, default=100)
    p.add_argument("--produtos", type=int, default=5)
    p.add_argument("--duracao", type=int, default=30, help="segundos de chegada de compradores")
    p.add_argument("--reserva", type=int, default=12, help="segundos até a reserva expirar")
    p.add_argument("--quedas", type=int, default=6)
    p.add_argument("--relatorio", type=Path)
    p.add_argument("--compose-file", action="append", default=[], help="arquivo extra")
    p.add_argument("--manter", action="store_true", help="não derruba o ambiente no fim")
    return p.parse_args()


def preparar_produtos(quantidade: int, unidades: int) -> list[int]:
    with psycopg.connect(BANCO) as db:
        db.execute("TRUNCATE products, orders, notifications RESTART IDENTITY CASCADE")
        for numero in range(1, quantidade + 1):
            db.execute(
                "INSERT INTO products (name, description, price, stock) VALUES (%s, '-', %s, %s)",
                (f"Produto {numero}", f"{numero * 37}.90", unidades),
            )
        db.execute(
            "INSERT INTO stock_movements (product_id, kind, quantity, created_at) "
            "SELECT id, 'inicial', stock, now() FROM products"
        )
        return [linha[0] for linha in db.execute("SELECT id FROM products ORDER BY id")]


def sortear_quedas(args: argparse.Namespace) -> list[tuple[float, str, float]]:
    """(instante, serviço, segundos fora do ar). Cada serviço cai ao menos uma vez."""
    sorteio = random.Random(f"quedas-{args.semente}")
    servicos = ["api", "db", "worker"]
    alvos = (servicos + sorteio.choices(servicos, k=max(0, args.quedas - 3)))[: args.quedas]
    sorteio.shuffle(alvos)
    faixa = args.duracao / max(1, len(alvos))
    return [
        (faixa * i + sorteio.uniform(0.2, 0.6) * faixa, alvo, sorteio.uniform(0.5, 2))
        for i, alvo in enumerate(alvos)
    ]


async def derrubar(ambiente: Ambiente, quedas, inicio: float, registro: list[str]) -> None:
    for instante, servico, fora_s in quedas:
        await asyncio.sleep(max(0, inicio + instante - time.monotonic()))
        await asyncio.to_thread(ambiente.matar, servico)
        caiu = time.monotonic() - inicio
        await asyncio.sleep(fora_s)
        await asyncio.to_thread(ambiente.religar, servico)
        registro.append(f"{caiu:.1f} s: `{servico}` morto, religado aos "
                        f"{time.monotonic() - inicio:.1f} s")


async def carga(args, ambiente: Ambiente, produtos: list[int]) -> tuple[Resultado, list[str]]:
    resultado, registro = Resultado(), []
    limites = httpx.Limits(max_connections=REQUISICOES_SIMULTANEAS, max_keepalive_connections=100)
    compradores = [
        Comprador(n, args.semente, produtos, args.duracao) for n in range(args.compradores)
    ]
    async with (
        httpx.AsyncClient(base_url=API, timeout=10, limits=limites) as api,
        httpx.AsyncClient(base_url=GATEWAY, timeout=10, limits=limites) as gateway,
    ):
        inicio = time.monotonic()
        await asyncio.gather(
            derrubar(ambiente, sortear_quedas(args), inicio, registro),
            *[c.comprar(api, gateway, args.reserva, resultado) for c in compradores],
        )
    return resultado, registro


def esperar_assentar(limite_s: int = 150) -> float:
    """Espera reservas vencerem e a outbox esvaziar, com o gateway ainda falhando."""
    inicio = time.monotonic()
    while time.monotonic() - inicio < limite_s:
        with psycopg.connect(BANCO) as db:
            (abertos,) = db.execute(
                "SELECT (SELECT count(*) FROM orders WHERE status = 'Pendente') + "
                "(SELECT count(*) FROM outbox WHERE done_at IS NULL)"
            ).fetchone()
        if not abertos:
            break
        time.sleep(1)
    return time.monotonic() - inicio


def percentis(valores: list[float]) -> str:
    if len(valores) < 2:
        return "sem dados"
    cortes = statistics.quantiles(valores, n=100)
    return (
        f"p50 {cortes[49]:.0f} ms, p95 {cortes[94]:.0f} ms, p99 {cortes[98]:.0f} ms, "
        f"máximo {max(valores):.0f} ms"
    )


def resumo_do_banco() -> list[tuple[str, str, int, int]]:
    with psycopg.connect(BANCO) as db:
        return db.execute(
            "SELECT o.status, o.payment_status, count(DISTINCT o.id), sum(i.quantity) "
            "FROM orders o JOIN order_items i ON i.order_id = o.id GROUP BY 1, 2 ORDER BY 1, 2"
        ).fetchall()


def montar_relatorio(
    args, resultado: Resultado, quedas: list[str], espera_s: float, invariantes: list[Invariante]
) -> str:
    def tabela(contagem) -> str:
        return "\n".join(f"| {k} | {v} |" for k, v in sorted(contagem.items()))

    aprovado = not any(i.violacoes for i in invariantes)
    linhas = [
        f"# Caos e carga: semente {args.semente}",
        "",
        f"**{'Todos os invariantes mantidos' if aprovado else 'INVARIANTES VIOLADOS'}.** "
        f"{args.compradores} compradores em {args.duracao} s, {args.unidades} unidades em "
        f"{args.produtos} produtos, reserva de {args.reserva} s. "
        f"Executado em {datetime.now(UTC):%Y-%m-%d %H:%M} UTC.",
        "",
        "```bash",
        f"python -m chaos.run --semente {args.semente} --compradores {args.compradores} "
        f"--unidades {args.unidades} --produtos {args.produtos} --duracao {args.duracao} "
        f"--reserva {args.reserva} --quedas {args.quedas}",
        "```",
        "",
        "## Invariantes",
        "",
        "| Invariante | Resultado |",
        "|---|---|",
    ]
    for i in invariantes:
        texto = "mantido" if not i.violacoes else (
            f"**{len(i.violacoes)} violação(ões)**: " + "; ".join(i.violacoes[:3])
        )
        linhas.append(f"| {i.nome} | {texto} |")
    linhas += ["", "## Pedidos", "", "| Status | Pagamento | Pedidos | Unidades |", "|---|---|---|---|"]
    linhas += [f"| {s} | {p} | {n} | {u} |" for s, p, n, u in resumo_do_banco()]
    linhas += [
        "",
        "## Respostas da API",
        "",
        "Códigos HTTP e erros de conexão, somando as novas tentativas dos clientes.",
        "",
        "| Resposta | Quantidade |",
        "|---|---|",
        tabela(resultado.respostas),
        "",
        f"Latência das respostas: {percentis(resultado.latencias_ms)}.",
        "",
        "## Pix e boletos que o cliente tentou pagar",
        "",
        "| Resultado | Quantidade |",
        "|---|---|",
        tabela(resultado.pagamentos),
        "",
        "## Quedas",
        "",
        *[f"- {q}" for q in quedas],
        "",
        f"Depois do último comprador, o sistema levou {espera_s:.0f} s para assentar.",
        "",
    ]
    return "\n".join(linhas)


def main() -> int:
    args = argumentos()
    ambiente = Ambiente(args.reserva, args.compose_file)
    ambiente.subir()
    try:
        por_produto = args.unidades // args.produtos
        produtos = preparar_produtos(args.produtos, por_produto)
        httpx.post(
            f"{GATEWAY}/sim/settings", json=FALHAS_DO_GATEWAY | {"seed": args.semente}
        ).raise_for_status()
        resultado, quedas = asyncio.run(carga(args, ambiente, produtos))
        espera_s = esperar_assentar()
        cobrancas = httpx.get(f"{GATEWAY}/sim/charges", timeout=30).json()
        with psycopg.connect(BANCO) as db:
            invariantes = verificar(db, cobrancas, resultado.confirmados, por_produto)
        relatorio = montar_relatorio(args, resultado, quedas, espera_s, invariantes)
    finally:
        if not args.manter:
            ambiente.descer()
    if args.relatorio:
        args.relatorio.parent.mkdir(parents=True, exist_ok=True)
        args.relatorio.write_text(relatorio, encoding="utf-8")
    print(relatorio)
    return int(any(i.violacoes for i in invariantes))


if __name__ == "__main__":
    sys.exit(main())
