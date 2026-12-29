"""Encontrado pelo simulador com 5.000 compradores: a API travava com o banco ocioso."""

import asyncio
import time
from collections import Counter

import httpx

from app.main import app


def test_rajada_de_leituras_nao_trava_a_api(loja, engine):
    """A rota terminava com a conexão aberta e esperava uma thread para montar a resposta;
    as threads estavam todas esperando uma conexão."""
    loja.criar_produto(estoque=1)

    async def rajada():
        transporte = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transporte, base_url="http://loja") as cliente:
            return await asyncio.gather(
                *[cliente.get("/products", timeout=None) for _ in range(200)]
            )

    inicio = time.monotonic()
    respostas = Counter(r.status_code for r in asyncio.run(rajada()))

    assert respostas == {200: 200}
    assert time.monotonic() - inicio < 10
    assert engine.pool.checkedout() == 0
