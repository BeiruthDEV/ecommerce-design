<div align="center">

# E-commerce

**Back-end de e-commerce que busca continuar correto sob concorrência e falhas, com front-end em React.**

[![React](https://img.shields.io/badge/React-18-61DAFB?style=for-the-badge&logo=react)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?style=for-the-badge&logo=typescript)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.169-009688?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com/)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python)](https://python.org/)
![License](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)

</div>

---

## Sobre o projeto

Sistema de e-commerce com catálogo, checkout, pagamento simulado e gestão de pedidos. O foco é mostrar o que quebra num checkout real e provar, com testes, que deixou de quebrar.

**Em evolução.** As falhas encontradas, com o estado de cada uma, estão em [`docs/diagnostico.md`](docs/diagnostico.md); as decisões, em [`docs/decisoes.md`](docs/decisoes.md).

> 📌 Origem acadêmica — desenvolvido como trabalho da disciplina de Arquitetura e Projeto de Software (Engenharia de Software, Universidade de Vassouras). Sendo evoluído para um projeto mais robusto com deploy, testes e banco de dados relacional em produção.

---

## Stack Técnica

**Frontend:** React 18 · TypeScript · Vite · Tailwind CSS

**Backend:** Python 3.11+ · FastAPI · Pydantic · SQLAlchemy · Alembic · PostgreSQL

**API:** REST — documentação interativa via Swagger em `/docs`, contrato em [`docs/openapi.json`](docs/openapi.json) e mudanças em [`docs/api-changes.md`](docs/api-changes.md)

---

## Funcionalidades

- Listagem de produtos com nome, descrição, preço, imagem e estoque
- Carrinho com adicionar, remover, alterar quantidade, subtotal, frete, desconto e total
- Checkout com nome, e-mail, endereço e forma de pagamento
- Pagamento simulado com Cartão de Crédito, Pix e Boleto
- Criação e persistência de pedidos no PostgreSQL
- Lista de pedidos com detalhes e mudança de status
- Notificações ao mudar o status do pedido (e-mail simulado e painel)

---

## Como rodar

### Backend

```bash
docker compose up --build
```

Requer Docker. Já aplica as migrações e cadastra os produtos iniciais. Testes e desenvolvimento local: [`backend/README.md`](backend/README.md).

- API: `http://localhost:8000`
- Docs: `http://localhost:8000/docs`

### Frontend

```bash
cd frontend
npm install
npm run dev
```

- App: `http://localhost:5173`

---

## Rotas da API

```
GET    /products
GET    /products/{product_id}
POST   /checkout
GET    /orders
GET    /orders/{order_id}
PATCH  /orders/{order_id}/status
GET    /notifications
```

---

## Fluxo de teste

1. Inicie o backend
2. Inicie o frontend
3. Adicione produtos ao carrinho
4. Preencha o checkout e escolha a forma de pagamento
5. Finalize o pedido e veja-o na aba Pedidos
6. Altere o status (Pago → Enviado → Entregue)
7. Observe as notificações no painel

---

## Roadmap

- [x] PostgreSQL com Docker Compose, migrações e CI
- [x] Estoque e pedido corretos sob concorrência
- [x] Reserva com expiração, idempotência e estorno
- [x] Testes de caos e carga
- [x] Contagem, devolução e compras de fornecedores
- [x] Previsão de demanda e reposição de estoque (falta medir com dados reais)
- [ ] Deploy
- [x] Autenticação nas rotas administrativas
- [ ] Cadastro e login de usuário (JWT)
- [ ] Painel admin para gestão de produtos e estoque

---

## Licença

MIT — uso livre para fins de estudo e portfólio.

---

<div align="center">

**[BeiruthDEV](https://github.com/BeiruthDEV)** · [LinkedIn](https://www.linkedin.com/in/matheusbeiruth)

</div>
