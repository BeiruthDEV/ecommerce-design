# Backend

API de e-commerce em FastAPI, SQLAlchemy e PostgreSQL. Requer Docker; para rodar os testes, também Python 3.12+.

## Subir o ambiente

A partir da raiz do repositório:

```bash
docker compose up --build
```

Sobe o PostgreSQL, aplica as migrações, cadastra os produtos iniciais e inicia o gateway de pagamento simulado, o worker e a API, em `http://localhost:8000` (documentação em `/docs`). As rotas administrativas pedem `Authorization: Bearer admin-local`. Para apagar também os dados: `docker compose down -v`.

Para pagar um Pix ou boleto no simulador, pegue a chave da cobrança em `http://localhost:9000/sim/charges` e envie:

```bash
curl -X POST http://localhost:9000/sim/charges/CHAVE/pay
```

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
python -m pytest
```

Os testes usam um banco separado (`ecommerce_test`) e sobem o próprio gateway simulado.

### Caos e carga

Sobe um ambiente à parte (portas 5434, 8100 e 9100), derruba API, worker e banco durante as compras e confere os invariantes no fim. Precisa do Docker e leva de 1 a 3 minutos:

```bash
python -m chaos.run --semente 42
```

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

O gateway e o worker são processos à parte:

```bash
docker compose up -d gateway
```

```bash
python -m app.worker
```

## Ao mudar um modelo ou uma rota

- Modelo: `alembic revision --autogenerate -m "descrição"` e revise o arquivo gerado.
- Contrato: `python -m app.export_openapi` e registre o efeito em [`docs/api-changes.md`](../docs/api-changes.md).

Os testes falham se um dos dois for esquecido.

## Organização

| Pasta | Responsabilidade |
|-------|------------------|
| `app/products` | Catálogo |
| `app/orders` | Checkout, pedidos, status e devoluções |
| `app/stock` | Saldo, livro de movimentações e contagem física |
| `app/purchasing` | Fornecedores, compras e recebimento |
| `app/payments` | Cliente do gateway, webhook e resultado dos pagamentos |
| `app/outbox` | Tarefas externas gravadas junto com o pedido |
| `app/worker.py` | Processo que executa a outbox e expira reservas |
| `app/notifications` | Avisos de mudança de status |
| `app/money.py` | Regra única de arredondamento |
| `app/replenishment` | Previsão de demanda e sugestão de compra |
| `app/supplier_messages` | Lê mensagens de fornecedor e propõe mudanças |
| `backtest` | Compara as políticas de compra em dados históricos |
| `evals` | Mensagens rotuladas e taxa de acerto do leitor |
| `chaos` | Simulador de compradores e quedas |
| `gateway_sim` | Gateway de pagamento simulado; não faz parte do sistema |
| `migrations` | Esquema do banco |
