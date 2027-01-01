import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError, TimeoutError

from app.admission import AdmissionLimit
from app.config import FRONTEND_ORIGINS
from app.notifications.routes import router as notification_router
from app.orders.routes import router as order_router
from app.payments.routes import router as payment_router
from app.products.routes import router as product_router
from app.purchasing.routes import router as purchasing_router
from app.replenishment.routes import router as replenishment_router
from app.stock.routes import router as stock_router
from app.supplier_messages.routes import router as supplier_message_router

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Mini E-commerce",
    description="API de e-commerce: catalogo, checkout, pedidos e notificacoes.",
    version="1.0.0",
)

app.add_middleware(AdmissionLimit)
app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(product_router)
app.include_router(order_router)
app.include_router(notification_router)
app.include_router(payment_router)
app.include_router(stock_router)
app.include_router(purchasing_router)
app.include_router(replenishment_router)
app.include_router(supplier_message_router)


@app.exception_handler(OperationalError)
@app.exception_handler(TimeoutError)
def database_unavailable(request: Request, error: Exception) -> JSONResponse:
    """Banco fora do ar ou sobrecarregado. A compra pode ter sido gravada ou não: o
    cliente deve repetir com a mesma Idempotency-Key."""
    logger.error("banco indisponivel em %s %s: %r", request.method, request.url.path, error)
    return JSONResponse(
        {"detail": "Servico temporariamente indisponivel. Tente novamente."},
        status_code=503,
        headers={"Retry-After": "1"},
    )


@app.get("/")
def health_check():
    return {"message": "Mini e-commerce rodando", "docs": "/docs"}
