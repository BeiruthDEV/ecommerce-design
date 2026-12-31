from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.database import RecordId, get_db
from app.products.models import Product
from app.purchasing import service
from app.purchasing.models import PurchaseOrder, Supplier, SupplyTerm
from app.purchasing.schemas import (
    PurchaseOrderRequest,
    PurchaseOrderResponse,
    ReceiptRequest,
    ScheduleRequest,
    SupplierRequest,
    SupplierResponse,
    SupplyTermData,
)

router = APIRouter(tags=["purchasing"], dependencies=[Depends(require_admin)])


@router.get("/suppliers", response_model=list[SupplierResponse])
def list_suppliers(db: Session = Depends(get_db)):
    return db.scalars(select(Supplier).order_by(Supplier.id)).all()


@router.post("/suppliers", response_model=SupplierResponse, status_code=201)
def create_supplier(payload: SupplierRequest, db: Session = Depends(get_db)):
    supplier = Supplier(name=payload.name)
    db.add(supplier)
    db.commit()
    return supplier


@router.put("/products/{product_id}/supply-terms", response_model=SupplyTermData)
def set_supply_terms(
    product_id: RecordId, payload: SupplyTermData, db: Session = Depends(get_db)
):
    if not db.get(Product, product_id) or not db.get(Supplier, payload.supplier_id):
        raise HTTPException(status_code=404, detail="Produto ou fornecedor nao encontrado")
    term = db.merge(SupplyTerm(product_id=product_id, **payload.model_dump()))
    db.commit()
    return term


@router.get("/purchase-orders", response_model=list[PurchaseOrderResponse])
def list_purchase_orders(late: bool = False, db: Session = Depends(get_db)):
    return service.list_purchase_orders(db, late)


@router.get("/purchase-orders/{purchase_order_id}", response_model=PurchaseOrderResponse)
def get_purchase_order(purchase_order_id: RecordId, db: Session = Depends(get_db)):
    order = db.get(PurchaseOrder, purchase_order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Pedido de compra nao encontrado")
    return order


@router.post("/purchase-orders", response_model=PurchaseOrderResponse, status_code=201)
def create_purchase_order(payload: PurchaseOrderRequest, db: Session = Depends(get_db)):
    return service.create_purchase_order(db, payload)


@router.post(
    "/purchase-orders/{purchase_order_id}/receipts",
    response_model=PurchaseOrderResponse,
    status_code=201,
)
def receive(
    purchase_order_id: RecordId,
    payload: ReceiptRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    order, created = service.receive(db, purchase_order_id, payload)
    if not created:
        response.status_code = 200
    return order


@router.put("/purchase-orders/{purchase_order_id}/schedule", response_model=PurchaseOrderResponse)
def reschedule(
    purchase_order_id: RecordId, payload: ScheduleRequest, db: Session = Depends(get_db)
):
    return service.reschedule(db, purchase_order_id, payload)
