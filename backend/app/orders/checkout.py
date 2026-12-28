from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.orders.models import Order, OrderItem
from app.orders.schemas import CheckoutRequest
from app.orders.service import update_status
from app.payments.methods import get_payment_method
from app.products.models import Product


def checkout(db: Session, payload: CheckoutRequest) -> Order:
    if not payload.items:
        raise HTTPException(status_code=400, detail="Carrinho vazio")

    products_by_id = _load_and_validate_products(db, payload)
    subtotal = sum(
        products_by_id[item.product_id].price * item.quantity for item in payload.items
    )
    shipping = 0.0 if subtotal >= 3000 else 39.9
    discount = subtotal * 0.05 if subtotal >= 5000 else 0.0
    total = round(subtotal + shipping - discount, 2)

    order = Order(
        customer_name=payload.customer_name,
        customer_email=payload.customer_email,
        address=payload.address,
        payment_method=payload.payment_method,
        payment_status="pendente",
        payment_details="Pagamento ainda nao processado.",
        status="Pendente",
        subtotal=round(subtotal, 2),
        shipping=shipping,
        discount=round(discount, 2),
        total=total,
    )
    db.add(order)
    db.flush()

    for item in payload.items:
        product = products_by_id[item.product_id]
        product.stock -= item.quantity
        db.add(
            OrderItem(
                order_id=order.id,
                product_id=product.id,
                product_name=product.name,
                quantity=item.quantity,
                unit_price=product.price,
            )
        )

    db.commit()

    payment = get_payment_method(payload.payment_method).pay(order.id, order.total)
    order.payment_status = payment.status
    order.payment_details = payment.message
    db.commit()

    if not payment.success:
        target_status = "Cancelado"
    elif payment.status == "aprovado":
        target_status = "Pago"
    else:
        target_status = "Pendente"

    return update_status(db, order.id, target_status)


def _load_and_validate_products(db: Session, payload: CheckoutRequest) -> dict[int, Product]:
    product_ids = {item.product_id for item in payload.items}
    products = db.query(Product).filter(Product.id.in_(product_ids)).all()
    products_by_id = {product.id: product for product in products}

    if len(products_by_id) != len(product_ids):
        raise HTTPException(status_code=404, detail="Produto do carrinho nao encontrado")

    for item in payload.items:
        product = products_by_id[item.product_id]
        if item.quantity > product.stock:
            raise HTTPException(
                status_code=400,
                detail=f"Estoque insuficiente para {product.name}",
            )
    return products_by_id
