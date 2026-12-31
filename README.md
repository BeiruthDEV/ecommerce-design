<p align="center">
  <img src="docs/readme/hero.svg" width="100%" alt="Design Shop: cinco regras, uma loja. A pilha de produtos se abre e cada peça mostra uma regra: estoque nunca negativo, nenhuma venda além do que existe, uma só cobrança, pagamento que vira entrega ou estorno, e saldo igual ao histórico.">
</p>

<p align="center">
  <a href="#a-loja"><img src="docs/readme/ir-loja.svg" width="23%" alt="Ver a loja"></a>
  <a href="#as-cinco-regras"><img src="docs/readme/ir-regras.svg" width="23%" alt="As regras"></a>
  <a href="#a-api"><img src="docs/readme/ir-api.svg" width="23%" alt="A API"></a>
  <a href="#rode-aí"><img src="docs/readme/ir-rodar.svg" width="23%" alt="Rodar aqui"></a>
</p>

<p align="center">
  <a href="https://github.com/BeiruthDEV/ecommerce-design/actions/workflows/ci.yml"><img src="https://github.com/BeiruthDEV/ecommerce-design/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
</p>

Design Shop é um e-commerce que continua correto quando duas pessoas compram a última unidade, o banco cai ou o pagamento demora. A primeira versão funcionava com um cliente de cada vez. Aqui estão o que quebrava com vários e o teste que prova cada correção.

<br>

## A loja

Role a página e a câmera percorre o headset, detalhe por detalhe, até chegar ao preço. São ilustrações 3D originais, modeladas em Python no Blender.

<img src="docs/readme/headset.webp" width="100%" alt="Gravação da loja: a câmera passa pelo arco, pelo microfone e pelas almofadas do headset e termina no preço, com o botão de adicionar ao carrinho.">

A pilha acompanha a compra inteira. Ela cresce no carrinho, aparece na confirmação e vira a imagem de cada pedido, sempre com os itens que estão lá.

<p align="center">
  <img src="docs/readme/tela-vitrine.webp" width="32%" alt="Vitrine com notebook e smartphone">
  <img src="docs/readme/tela-carrinho.webp" width="32%" alt="Carrinho com quatro peças empilhadas, régua de frete e total">
  <img src="docs/readme/tela-confirmacao.webp" width="32%" alt="Confirmação de pedido pago, com a pilha comprada">
</p>

<img src="docs/readme/celular.webp" width="100%" alt="A loja no celular: abertura, carrinho e pedido pago">

<br>

## O que quebrava

| Situação | Antes | Agora |
|---|---|---|
| Dois clientes compram a última unidade | Duas vendas, e o estoque terminava em 0, parecendo certo | Uma venda; o outro é avisado |
| O mesmo produto aparece duas vezes no carrinho | Estoque em −2 | Quantidades somadas antes da baixa |
| Cartão recusado | O produto sumia do estoque para sempre | Volta ao estoque |
| Pix ou boleto nunca pago | Segurava a unidade para sempre | A reserva expira |
| O servidor cai logo depois de cobrar | Cliente cobrado duas vezes ao tentar de novo | Mesma cobrança, reconhecida pela chave |
| Qualquer pessoa muda o status do pedido | Um anônimo marcava o próprio Pix como pago | Só o gateway confirma pagamento |
| R$ 569,80 no Pix | Cobrava R$ 569,79 | Valor exato |

São 18 falhas ao todo, com causa e reprodução, em [`docs/diagnostico.md`](docs/diagnostico.md).

<br>

## As cinco regras

Elas nunca podem quebrar:

1. O estoque disponível nunca fica negativo.
2. Não se vende mais unidades do que existem.
3. Nenhum pedido é cobrado duas vezes.
4. Todo pagamento aprovado termina em pedido atendido ou estorno.
5. O saldo de cada produto bate com a soma das movimentações.

Um simulador solta os compradores e mata API, worker e banco com `SIGKILL` no meio das compras. No fim, compara o banco com o gateway, pedido a pedido.

| Cenário | Resultado |
|---|---|
| 1.000 compradores, 100 unidades, 6 quedas | Os cinco mantidos |
| 5.000 compradores, 500 unidades, 8 quedas | Os cinco mantidos |
| O mesmo simulador, com a proteção de estoque removida | Reprovado nos 5 produtos |
| O mesmo simulador, com a cobrança repetida após timeout | Reprovado, 16 cobranças sem pedido |

As duas últimas linhas mostram que o simulador sabe reprovar. Relatórios em [`docs/caos`](docs/caos).

<br>

## Como funciona

```mermaid
flowchart LR
    Cliente -->|compra| API
    API -->|"pedido, baixa e tarefa<br/>na mesma transação"| DB[(PostgreSQL)]
    Worker -->|executa tarefas| DB
    API -->|cobra| Gateway[Gateway simulado]
    Worker -->|"confere, estorna,<br/>encerra"| Gateway
    Gateway -->|webhook assinado| API
```

<img src="docs/readme/facade.svg" width="100%" alt="checkout() confere o estoque, calcula frete e desconto, grava o pedido, cobra e avisa quem precisa saber">

- **Baixa de estoque em um só comando.** O banco confere e subtrai de uma vez, então não há intervalo para outro comprador entrar.
- **Tarefa gravada junto com o pedido.** Se a API morre antes de cobrar, o worker encontra a tarefa e termina.
- **Toda cobrança e todo estorno têm chave.** Repetir não cobra de novo.
- **Livro de movimentações.** Cada mudança de saldo tem motivo e origem.

É um monólito modular, sem fila externa nem cache: nenhuma medição mostrou necessidade. As escolhas e o que foi descartado estão em [`docs/decisoes.md`](docs/decisoes.md).

A primeira versão era organizada em cinco padrões de projeto (Facade, Factory, Strategy, Observer e Singleton). Nenhum deles impedia a venda dupla ou a cobrança repetida, e as classes saíram. A avaliação de cada padrão está em [`docs/diagnostico.md`](docs/diagnostico.md#padrões-de-projeto-o-que-sai-e-o-que-fica).

As regras da loja:

| Quando | Acontece |
| :--- | :--- |
| Subtotal abaixo de R$ 3.000 | Frete de R$ 39,90 |
| Subtotal a partir de R$ 3.000 | Frete grátis |
| Subtotal a partir de R$ 5.000 | 5% de desconto |
| Cartão com total acima de R$ 12.000 | Pagamento recusado e pedido cancelado |
| Pedido cancelado | Os itens voltam ao estoque uma única vez, e o pedido não é reativado |

<br>

## Além da venda

| Parte | Situação |
|---|---|
| Contagem física, avaria, devolução e estorno parcial | Pronto. Regras em [`docs/regras.md`](docs/regras.md) |
| Compras: entrega parcial, atraso e desistência | Pronto |
| Sugestão de compra com previsão de demanda | Funciona, mas **não supera a regra simples em geral**. Ganha com orçamento apertado e perde com folga. Só medido com dados sintéticos: [`docs/previsao.md`](docs/previsao.md) |
| Leitura de mensagens de fornecedor por modelo de linguagem | Propõe, e uma pessoa aprova. **Acerto e custo do modelo ainda não medidos**: [`docs/mensagens.md`](docs/mensagens.md) |

<br>

## Rode aí

Requer Docker, para a API, e Node.js, para a loja. Use dois terminais.

**1. API, banco, worker e gateway simulado**

```bash
docker compose up --build
```

**2. Loja**

```bash
cd frontend
npm install
npm run dev
```

Abra **http://localhost:5173** e monte uma pilha.

### Reproduzir as medições

Com Python 3.12+ e as dependências instaladas ([passo a passo](backend/README.md)), a partir de `backend/`:

| Comando | O que faz |
|---|---|
| `python -m pytest` | Todos os testes, em PostgreSQL real |
| `python -m chaos.run --semente 42` | Compradores e quedas; 1 a 3 minutos |
| `python -m backtest.run --sintetico` | Compara as políticas de compra |
| `python -m evals.run` | Taxa de acerto do leitor de mensagens |

Para testar a loja no navegador, com a API no ar, rode `npx playwright install chromium` e `npm run e2e` em `frontend/`. As compras do teste ficam no banco local.

Tudo roda no GitHub Actions a cada push, menos o backtest e a avaliação do leitor.

<br>

## A API

A documentação interativa fica em **http://localhost:8000/docs**. Rotas com cadeado pedem `Authorization: Bearer admin-local`.

| Método | Rota | O que faz |
| :--- | :--- | :--- |
| `GET` | `/products` | Lista os produtos |
| `POST` | `/checkout` | Cria e cobra um pedido. Aceita `Idempotency-Key` |
| `GET` | `/tracking` | Mostra ao cliente o pedido dele, pelo código recebido na compra |
| `GET` 🔒 | `/orders` | Lista os pedidos |
| `PATCH` 🔒 | `/orders/{order_id}/status` | Muda o status |
| `GET` 🔒 | `/notifications` | Lista os avisos |

A loja usa as três primeiras. Estoque, compras, devoluções e reposição estão na documentação interativa e em [`docs/openapi.json`](docs/openapi.json).

Cada mudança de status gera um aviso:

<img src="docs/readme/observer.svg" width="100%" alt="Cada mudança de status chega ao e-mail simulado e ao painel">

<br>

## Limitações

- **O gateway de pagamento é simulado.** Um real precisa aceitar chave de idempotência e estorno parcial com chave.
- **As latências medidas não preveem produção.** Compradores, API e banco dividiram a mesma máquina de 4 CPUs.
- **Há um único token administrativo.** O sistema não sabe qual pessoa fez cada ação.
- **Não há tela administrativa.** Mudar status e ver todos os pedidos exige `/docs` ou `curl`.
- **O cliente só vê os pedidos no navegador em que comprou.** Não há cadastro, e o e-mail é simulado.
- **Os prazos de devolução não passaram por revisão jurídica.**
- **Não há deploy.**

<br>

## Por dentro

| Camada | Feita com |
| :--- | :--- |
| Loja | React 19, TypeScript, Vite, Tailwind CSS |
| API | Python, FastAPI, Pydantic, SQLAlchemy, Alembic |
| Banco | PostgreSQL 16 |
| Imagens | Blender (Cycles), por código |

As pastas do back-end estão em [`backend/README.md`](backend/README.md). Conceito, paleta e referências da loja, em [`docs/redesign.md`](docs/redesign.md).

O projeto nasceu na disciplina de Arquitetura e Projeto de Software, no curso de Engenharia de Software da Universidade de Vassouras.

<br>

<a href="LICENSE"><img src="docs/readme/rodape.svg" width="100%" alt="Agora desmonte. Licença MIT: use para estudar, copiar e quebrar."></a>

<p align="center">
  Feito por <a href="https://github.com/BeiruthDEV"><b>BeiruthDEV</b></a>. Vamos conversar no <a href="https://www.linkedin.com/in/matheusbeiruth"><b>LinkedIn</b></a>.
</p>
