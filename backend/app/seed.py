from decimal import Decimal

from app.database import SessionLocal
from app.models import Product
from app.stock.models import MovementKind
from app.stock.service import record_movement


PRODUCTS = [
    {
        "name": "Notebook Gamer",
        "description": "Notebook com placa dedicada, 16GB de RAM e SSD NVMe para jogos e projetos pesados.",
        "price": Decimal("6899.90"),
        "image_url": "https://images.unsplash.com/photo-1603302576837-37561b2e2302?auto=format&fit=crop&w=900&q=80",
        "stock": 8,
    },
    {
        "name": "Smartphone",
        "description": "Smartphone 5G com tela OLED, camera tripla e bateria para o dia todo.",
        "price": Decimal("2499.00"),
        "image_url": "https://images.unsplash.com/photo-1598327105666-5b89351aff97?auto=format&fit=crop&w=900&q=80",
        "stock": 18,
    },
    {
        "name": "Headset",
        "description": "Headset gamer com som espacial, microfone removivel e almofadas confortaveis.",
        "price": Decimal("399.90"),
        "image_url": "https://images.unsplash.com/photo-1599669454699-248893623440?auto=format&fit=crop&w=900&q=80",
        "stock": 25,
    },
    {
        "name": "Teclado Mecanico",
        "description": "Teclado mecanico ABNT2 com switches tateis, iluminacao RGB e cabo removivel.",
        "price": Decimal("529.90"),
        "image_url": "https://images.unsplash.com/photo-1618384887929-16ec33fab9ef?auto=format&fit=crop&w=900&q=80",
        "stock": 16,
    },
    {
        "name": "Monitor",
        "description": "Monitor 27 polegadas QHD, 144Hz, painel IPS e suporte com ajuste de altura.",
        "price": Decimal("1799.90"),
        "image_url": "https://images.unsplash.com/photo-1527443224154-c4a3942d3acf?auto=format&fit=crop&w=900&q=80",
        "stock": 10,
    },
]


def run_seed() -> None:
    db = SessionLocal()
    try:
        existing = db.query(Product).count()
        if existing:
            print("Seed ignorado: produtos ja cadastrados.")
            return
        for data in PRODUCTS:
            product = Product(**data | {"stock": 0})
            db.add(product)
            db.flush()
            record_movement(db, product.id, data["stock"], MovementKind.INITIAL)
        db.commit()
        print("Seed concluido: produtos iniciais cadastrados.")
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
