"""Comportamento de cada comprador. Todas as escolhas vêm da semente."""

import asyncio
import random
import time
from collections import Counter
from dataclasses import dataclass, field

import httpx

MAX_TENTATIVAS = 8
# Acima disso a fila interna do httpx consome a CPU, e a carga não chega à API.
REQUISICOES_SIMULTANEAS = 300


@dataclass
class Resultado:
    respostas: Counter = field(default_factory=Counter)
    desfechos: Counter = field(default_factory=Counter)
    latencias_ms: list[float] = field(default_factory=list)
    confirmados: set[int] = field(default_factory=set)
    pagamentos: Counter = field(default_factory=Counter)
    vagas: asyncio.Semaphore = field(
        default_factory=lambda: asyncio.Semaphore(REQUISICOES_SIMULTANEAS)
    )


class Comprador:
    def __init__(self, numero: int, semente: int, produtos: list[int], duracao_s: float):
        sorteio = random.Random(f"{semente}-{numero}")
        self.sorteio = sorteio
        self.chegada_s = sorteio.uniform(0, duracao_s)
        self.chave = f"caos-{semente}-{numero:06d}"
        # Produtos em ordem qualquer e às vezes repetidos, como carrinhos de verdade.
        itens = sorteio.choices(produtos, k=sorteio.choice([1, 1, 2, 3]))
        self.corpo = {
            "customer_name": f"Comprador {numero}",
            "customer_email": f"comprador{numero}@example.com",
            "address": "Rua do Caos, 1",
            "payment_method": sorteio.choices(["cartao", "pix", "boleto"], [50, 40, 10])[0],
            "items": [{"product_id": p, "quantity": 1} for p in itens],
        }
        self.duplo_clique = sorteio.random() < 0.10
        self.desiste_no_primeiro_erro = sorteio.random() < 0.15
        self.insiste_sem_estoque = sorteio.random() < 0.50
        self.paga = sorteio.random() < 0.80

    async def comprar(
        self, api: httpx.AsyncClient, gateway: httpx.AsyncClient, reserva_s: int, r: Resultado
    ) -> None:
        await asyncio.sleep(self.chegada_s)
        cliques = 2 if self.duplo_clique else 1
        pedidos = await asyncio.gather(*[self._tentar(api, r) for _ in range(cliques)])
        pedido = next((p for p in pedidos if p), None)
        if not pedido:
            r.desfechos["sem_pedido"] += 1
            return
        r.desfechos["com_pedido"] += 1
        if self.corpo["payment_method"] != "cartao" and self.paga:
            # Parte paga em cima da hora ou depois de a reserva vencer.
            await asyncio.sleep(self.sorteio.uniform(0, reserva_s * 1.3))
            await self._pagar(api, gateway, r)

    async def _tentar(self, api: httpx.AsyncClient, r: Resultado) -> dict | None:
        for _ in range(MAX_TENTATIVAS):
            try:
                async with r.vagas:
                    inicio = time.perf_counter()
                    resposta = await api.post(
                        "/checkout", json=self.corpo, headers={"Idempotency-Key": self.chave}
                    )
            except httpx.HTTPError as erro:
                r.respostas[type(erro).__name__] += 1
                codigo = None
            else:
                codigo = resposta.status_code
                r.respostas[str(codigo)] += 1
                r.latencias_ms.append((time.perf_counter() - inicio) * 1000)
            if codigo in (200, 201):
                pedido = resposta.json()
                r.confirmados.add(pedido["id"])
                return pedido
            if codigo is not None and codigo < 500:
                if not self.insiste_sem_estoque:
                    return None
                await asyncio.sleep(self.sorteio.uniform(2, 6))
            elif self.desiste_no_primeiro_erro:
                return None
            else:
                await asyncio.sleep(self.sorteio.uniform(0.2, 1.5))
        return None

    async def _pagar(
        self, api: httpx.AsyncClient, gateway: httpx.AsyncClient, r: Resultado
    ) -> None:
        # Repetir a compra com a mesma chave devolve o pedido atual, já com o código.
        pedido = await self._tentar(api, r)
        codigo = pedido["payment_details"] if pedido else ""
        resposta = await gateway.post("/sim/pay", json={"details": codigo})
        r.pagamentos[{200: "pago", 409: "cobranca_ja_encerrada"}.get(
            resposta.status_code, "sem_codigo"
        )] += 1
