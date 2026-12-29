import asyncio

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.database import MAX_CONNECTIONS

MAX_WAIT_SECONDS = 5


class AdmissionLimit:
    """Deixa entrar só quantas requisições o pool de conexões atende.

    Entre a rota terminar e a resposta ser montada, a requisição segura a conexão e espera
    uma thread. Sem limite, as threads acabam todas esperando conexão e a API trava. Como
    cada requisição usa no máximo uma conexão, com o limite o pool nunca se esgota.
    """

    def __init__(self, app: ASGIApp):
        self.app = app
        self.slots = asyncio.Semaphore(MAX_CONNECTIONS)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        try:
            async with asyncio.timeout(MAX_WAIT_SECONDS):
                await self.slots.acquire()
        except TimeoutError:
            response = JSONResponse(
                {"detail": "Muitos acessos agora. Tente novamente."},
                status_code=503,
                headers={"Retry-After": "1"},
            )
            return await response(scope, receive, send)
        try:
            await self.app(scope, receive, send)
        finally:
            self.slots.release()
