<p align="center">
  <img src="docs/readme/hero.svg" width="100%" alt="Design Shop: cinco padrões, uma loja. A pilha de produtos se abre e cada peça mostra um padrão: Facade, Observer, Strategy, Factory Method e Singleton.">
</p>

<p align="center">
  <a href="#a-loja"><img src="docs/readme/ir-loja.svg" width="23%" alt="Ver a loja"></a>
  <a href="#os-cinco-padrões"><img src="docs/readme/ir-padroes.svg" width="23%" alt="Os padrões"></a>
  <a href="#a-api"><img src="docs/readme/ir-api.svg" width="23%" alt="A API"></a>
  <a href="#rode-aí"><img src="docs/readme/ir-rodar.svg" width="23%" alt="Rodar aqui"></a>
</p>

<br>

Design Shop é um e-commerce completo: vitrine, carrinho, checkout, pagamento simulado e pedidos. Por baixo, cinco padrões de projeto clássicos (GoF) resolvem problemas que a loja tem de verdade.

O pedido entra pelo topo da pilha, no **Facade**, e tudo se apoia na base, o **Singleton**.

<br>

## A loja

Role a página e a câmera percorre o headset, detalhe por detalhe, até chegar ao preço. São ilustrações 3D originais, modeladas em Python no Blender.

<img src="docs/readme/headset.webp" width="100%" alt="Gravação da loja: a câmera passa pelo arco, pelo microfone e pelas almofadas do headset e termina no preço, com o botão de adicionar ao carrinho.">

A pilha acompanha a compra inteira. Ela cresce no carrinho, aparece na confirmação e vira a imagem de cada pedido, sempre com os itens que estão lá.

<p align="center">
  <img src="docs/readme/tela-vitrine.webp" width="49%" alt="Vitrine com notebook e smartphone">
  <img src="docs/readme/tela-carrinho.webp" width="49%" alt="Carrinho com quatro peças empilhadas, régua de frete e total">
  <img src="docs/readme/tela-confirmacao.webp" width="49%" alt="Confirmação de pedido pago, com a pilha comprada">
  <img src="docs/readme/tela-pedidos.webp" width="49%" alt="Histórico de pedidos com mudança de status e avisos do Observer">
</p>

<img src="docs/readme/celular.webp" width="100%" alt="A loja no celular: abertura, carrinho e pedido pago">

<br>

## Os cinco padrões

### Facade

O checkout tem cinco etapas. Quem chama só conhece uma.

<img src="docs/readme/facade.svg" width="100%" alt="checkout() confere o estoque, calcula frete e desconto, grava o pedido, cobra e avisa quem precisa saber">

<details>
<summary><b>Ver no código</b></summary>
<br>

A rota entrega o carrinho e recebe o pedido pronto:

```python
CheckoutFacade(db).checkout(payload)
```

[`patterns/facade/checkout_facade.py`](backend/app/patterns/facade/checkout_facade.py)

</details>

### Factory Method

O checkout diz o nome da forma de pagamento. A fábrica devolve a classe certa.

<img src="docs/readme/factory.svg" width="100%" alt="pix vira PixPayment, cartao vira CreditCardPayment, boleto vira BoletoPayment">

<details>
<summary><b>Ver no código</b></summary>
<br>

```python
strategies = {
    "cartao": CreditCardPayment,
    "pix": PixPayment,
    "boleto": BoletoPayment,
}
```

Trecho resumido. O original também aceita `cartao_credito` e `credit_card`, e responde 400 a um nome desconhecido.

[`patterns/factory/payment_factory.py`](backend/app/patterns/factory/payment_factory.py)

</details>

### Strategy

Cartão, Pix e boleto se comportam de jeitos diferentes atrás da mesma chamada.

<img src="docs/readme/strategy.svg" width="100%" alt="pay(order): cartão aprova na hora até 12 mil reais, Pix gera o código e fica pendente, boleto gera a linha digitável e fica pendente">

<details>
<summary><b>Ver no código</b></summary>
<br>

```python
class PaymentStrategy(ABC):
    @abstractmethod
    def pay(self, order: Order) -> PaymentResult: ...
```

Para aceitar uma nova forma de pagamento, crie outra classe com `pay` e registre o nome dela na fábrica. O checkout não muda.

[`patterns/strategy/`](backend/app/patterns/strategy)

</details>

### Observer

O pedido muda de status e avisa todo mundo, sem saber quem está ouvindo.

<img src="docs/readme/observer.svg" width="100%" alt="Cada mudança de status chega ao e-mail simulado, ao painel e ao console">

<details>
<summary><b>Ver no código</b></summary>
<br>

```python
subject = OrderStatusSubject()
subject.attach(EmailNotificationObserver(self.db))
subject.attach(DashboardNotificationObserver(self.db))
subject.attach(ConsoleLogObserver())
subject.notify(order, old_status, status)
```

[`patterns/observer/`](backend/app/patterns/observer) e [`services/order_service.py`](backend/app/services/order_service.py)

</details>

### Singleton

Uma única engine do banco para a aplicação inteira, mesmo com várias threads.

<img src="docs/readme/singleton.svg" width="100%" alt="Produtos, checkout, pedidos e avisos usam a mesma engine">

<details>
<summary><b>Ver no código</b></summary>
<br>

```python
def __new__(cls):
    if cls._instance is None:
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialize()
    return cls._instance
```

[`config/database_singleton.py`](backend/app/config/database_singleton.py)

</details>

<br>

## O caminho de um pedido

Os cinco trabalhando juntos, do clique em "Finalizar pedido" até o aviso no painel.

```mermaid
sequenceDiagram
    actor Cliente
    participant Facade as CheckoutFacade
    participant Factory as PaymentFactory
    participant Strategy as PaymentStrategy
    participant Pedidos as OrderService
    participant Observers

    Cliente->>Facade: POST /checkout
    Facade->>Facade: confere estoque, calcula e grava
    Facade->>Factory: create("pix")
    Factory-->>Facade: PixPayment
    Facade->>Strategy: pay(order)
    Strategy-->>Facade: código Pix, pendente
    Facade->>Pedidos: update_status("Pendente")
    Pedidos->>Observers: notify(order)
    Observers-->>Observers: e-mail, painel, console
    Facade-->>Cliente: pedido criado
```

As regras da loja:

| Quando | Acontece |
| :--- | :--- |
| Subtotal abaixo de R$ 3.000 | Frete de R$ 39,90 |
| Subtotal a partir de R$ 3.000 | Frete grátis |
| Subtotal a partir de R$ 5.000 | 5% de desconto |
| Cartão com total acima de R$ 12.000 | Pagamento recusado e pedido cancelado |
| Pedido cancelado | Os itens voltam ao estoque, uma única vez |

<br>

## Rode aí

Você precisa de Python 3.11+ e Node.js. Use dois terminais.

**1. API**

```bash
cd backend
python -m venv venv
source venv/bin/activate      # no Windows: venv\Scripts\activate
pip install -r requirements.txt
python -m app.seed            # cadastra os cinco produtos
uvicorn app.main:app --reload
```

**2. Loja**

```bash
cd frontend
npm install
npm run dev
```

Abra **http://localhost:5173** e monte uma pilha. Depois, mude o status do pedido na aba Pedidos e veja os avisos do Observer chegarem.

<details>
<summary><b>Rodar os testes</b></summary>
<br>

Sete testes cobrem o estoque ao pagar, recusar, cancelar e reativar pedidos.

```bash
cd backend
python -m unittest
```

</details>

<br>

## A API

Com o backend no ar, a documentação interativa fica em **http://localhost:8000/docs**.

| Método | Rota | O que faz |
| :--- | :--- | :--- |
| `GET` | `/products` | Lista os produtos |
| `GET` | `/products/{product_id}` | Mostra um produto |
| `POST` | `/checkout` | Cria e cobra um pedido |
| `GET` | `/orders` | Lista os pedidos |
| `GET` | `/orders/{order_id}` | Mostra um pedido |
| `PATCH` | `/orders/{order_id}/status` | Muda o status e avisa os observers |
| `GET` | `/notifications` | Lista os avisos |

<br>

## Por dentro

| Camada | Feita com |
| :--- | :--- |
| Loja | React 19, TypeScript, Vite, Tailwind CSS |
| API | Python, FastAPI, Pydantic, SQLAlchemy |
| Banco | SQLite |
| Imagens | Blender (Cycles), por código |

```text
backend/app/patterns   facade, factory, strategy e observer
backend/app/config     singleton do banco
backend/tests          testes de estoque
frontend/src           a loja
design/render          modelos 3D dos produtos
design/readme          gerador das artes desta página
docs/redesign.md       conceito, paleta, referências e motion
```

**Próximas peças da pilha**

- [ ] Testes unitários para cada padrão
- [ ] PostgreSQL com Docker Compose
- [ ] Deploy com CI/CD (GitHub Actions e Render)
- [ ] Padrão Repository no acesso a dados
- [ ] Cadastro e login com JWT
- [ ] Painel para gerenciar produtos e estoque

O projeto nasceu na disciplina de Arquitetura e Projeto de Software, no curso de Engenharia de Software da Universidade de Vassouras.

<br>

<a href="LICENSE"><img src="docs/readme/rodape.svg" width="100%" alt="Agora desmonte. Licença MIT: use para estudar, copiar e quebrar."></a>

<p align="center">
  Feito por <a href="https://github.com/BeiruthDEV"><b>BeiruthDEV</b></a>. Vamos conversar no <a href="https://www.linkedin.com/in/matheusbeiruth"><b>LinkedIn</b></a>.
</p>
