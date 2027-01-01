"""Sobe a demonstração num só servidor: migrações, seed, gateway, worker e API.

    python -m demo.start

A hospedagem gratuita não oferece um processo separado para o worker. Fora da
demonstração, use o compose.yaml, em que cada parte roda sozinha.
"""

import os
import signal
import subprocess
import sys
import threading

PORT = os.getenv("PORT", "8000")
GATEWAY_PORT = os.getenv("GATEWAY_PORT", "9000")
RESTOCK_EVERY = 60


def python(*args: str) -> list[str]:
    return [sys.executable, "-m", *args]


def serve(app: str, host: str, port: str) -> list[str]:
    return python("uvicorn", app, "--host", host, "--port", port)


def main() -> int:
    # O gateway só escuta dentro do servidor: as rotas /sim deixam "pagar" qualquer Pix.
    os.environ["GATEWAY_URL"] = f"http://127.0.0.1:{GATEWAY_PORT}"
    os.environ["WEBHOOK_URL"] = f"http://127.0.0.1:{PORT}/webhooks/payments"
    subprocess.run(python("alembic", "upgrade", "head"), check=True)
    subprocess.run(python("app.seed"), check=True)

    stop = threading.Event()
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stop.set())

    children = [
        subprocess.Popen(command)
        for command in (
            serve("gateway_sim.main:app", "127.0.0.1", GATEWAY_PORT),
            python("app.worker"),
            serve("app.main:app", "0.0.0.0", PORT),
        )
    ]
    from demo.restock import restock

    failed = False
    waited = RESTOCK_EVERY
    while not stop.wait(1):
        # Se uma parte cai, o servidor inteiro cai, e a hospedagem o reinicia.
        if any(child.poll() is not None for child in children):
            failed = True
            break
        waited += 1
        if waited >= RESTOCK_EVERY:
            waited = 0
            try:
                restock()
            except Exception as error:  # banco fora do ar não derruba a demonstração
                print(f"reposicao falhou: {error!r}", file=sys.stderr)

    for child in children:
        child.terminate()
    for child in children:
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
