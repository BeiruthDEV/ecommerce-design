# Backend

API de e-commerce em FastAPI, SQLAlchemy e PostgreSQL. Requer Docker; para rodar os testes, também Python 3.11+.

## Subir o ambiente

A partir da raiz do repositório:

```bash
docker compose up --build
```

Sobe o PostgreSQL, aplica as migrações, cadastra os produtos iniciais e inicia a API em `http://localhost:8000` (documentação em `/docs`). As rotas administrativas pedem `Authorization: Bearer admin-local`. Para apagar também os dados: `docker compose down -v`.

## Testes

Com o banco no ar, a partir de `backend/`:

```bash
python -m venv venv
```

```bash
source venv/bin/activate   # Windows: venv\Scripts\activate
```

```bash
pip install -r requirements-dev.txt
```

```bash
cp .env.example .env
```

```bash
python -m pytest -m "not falha_aberta"
```

Os testes usam um banco separado (`ecommerce_test`). Sem o filtro, rodam também os marcados com `falha_aberta`, que reproduzem as falhas de [`docs/diagnostico.md`](../docs/diagnostico.md) ainda sem correção e por isso falham.

## Desenvolver sem recompilar a imagem

Com o `.env` criado, suba só o banco (`docker compose up -d db`) e rode:

```bash
alembic upgrade head
```

```bash
python -m app.seed
```

```bash
uvicorn app.main:app --reload
```

## Ao mudar um modelo ou uma rota

- Modelo: `alembic revision --autogenerate -m "descrição"` e revise o arquivo gerado.
- Contrato: `python -m app.export_openapi` e registre o efeito em [`docs/api-changes.md`](../docs/api-changes.md).

Os testes falham se um dos dois for esquecido.

## Organização

| Pasta | Responsabilidade |
|-------|------------------|
| `app/products` | Catálogo |
| `app/orders` | Checkout, pedidos e status |
| `app/stock` | Saldo e livro de movimentações |
| `app/payments` | Meios de pagamento simulados |
| `app/notifications` | Avisos de mudança de status |
| `app/money.py` | Regra única de arredondamento |
| `migrations` | Esquema do banco |
