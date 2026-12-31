import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { api, ApiError, ConnectionError, type Purchase } from "./api/client";
import { Footer } from "./components/Footer";
import { Header } from "./components/Header";
import { Notice } from "./components/Notice";
import { ptBR } from "./lib/format";
import { saveCode, savedCodes } from "./lib/myOrders";
import { priceCart } from "./lib/pricing";
import { goTo, hrefOf, useTab } from "./lib/route";
import { CartPage } from "./pages/CartPage";
import { OrdersPage } from "./pages/OrdersPage";
import { ProductsPage } from "./pages/ProductsPage";
import type {
  CartItem,
  CheckoutForm,
  Notice as NoticeType,
  Order,
  Product,
} from "./types";

const TITLES = {
  products: "Design Shop | Monte o seu setup",
  cart: "Carrinho | Design Shop",
  orders: "Meus pedidos | Design Shop",
};

const explain = (error: unknown, fallback: string) =>
  error instanceof ConnectionError
    ? `${error.message} Verifique se o backend está rodando.`
    : error instanceof Error
      ? ptBR(error.message)
      : fallback;

/** Sem resposta clara, a compra pode ter sido gravada ou não. */
const isUncertain = (error: unknown) =>
  error instanceof ConnectionError || (error instanceof ApiError && error.status >= 500);

function newKey() {
  // crypto.randomUUID só existe em HTTPS e em localhost.
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

function App() {
  const tab = useTab();
  const [products, setProducts] = useState<Product[]>([]);
  const [cart, setCart] = useState<CartItem[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [loadingProducts, setLoadingProducts] = useState(true);
  const [loadingOrders, setLoadingOrders] = useState(true);
  const [productsError, setProductsError] = useState<string | null>(null);
  const [ordersError, setOrdersError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<NoticeType | null>(null);
  const [latestId, setLatestId] = useState<number | null>(null);
  const [checkoutForm, setCheckoutForm] = useState<CheckoutForm>({
    customer_name: "",
    customer_email: "",
    address: "",
    payment_method: "pix",
  });
  const noticeId = useRef(0);
  /** Compra enviada sem resposta clara: repetir igual usa a mesma chave. */
  const unanswered = useRef<{ purchase: string; key: string } | null>(null);

  const price = useMemo(() => priceCart(cart), [cart]);
  const units = cart.reduce((sum, item) => sum + item.quantity, 0);

  const notify = useCallback((next: Omit<NoticeType, "id">) => {
    noticeId.current += 1;
    setNotice({ ...next, id: noticeId.current });
  }, []);
  const dismiss = useCallback(() => setNotice(null), []);

  const loadProducts = useCallback(async () => {
    try {
      const fresh = await api.listProducts();
      setProducts(fresh);
      setProductsError(null);
      // O carrinho guarda uma cópia do produto: preço e estoque precisam acompanhar a loja.
      setCart((current) =>
        current.flatMap((item) => {
          const product = fresh.find((entry) => entry.id === item.product.id);
          const quantity = Math.min(item.quantity, product?.stock ?? 0);
          return product && quantity > 0 ? [{ product, quantity }] : [];
        }),
      );
    } catch (error) {
      setProductsError(explain(error, "Erro ao carregar os produtos."));
    }
  }, []);

  const loadOrders = useCallback(async () => {
    const results = await Promise.allSettled(savedCodes().map(api.trackOrder));
    const found = results.flatMap((result) => (result.status === "fulfilled" ? [result.value] : []));
    // 404: o banco foi recriado. O código fica guardado, mas não é uma falha a mostrar.
    const failure = results.find(
      (result) =>
        result.status === "rejected" &&
        !(result.reason instanceof ApiError && result.reason.status === 404),
    );
    // Junta em vez de trocar: uma compra pode ter terminado enquanto a consulta estava no ar,
    // e o que não respondeu agora continua como estava na tela.
    setOrders((current) =>
      [...found, ...current.filter((order) => !found.some(({ id }) => id === order.id))].sort(
        (a, b) => b.id - a.id,
      ),
    );
    setOrdersError(
      failure?.status === "rejected"
        ? explain(failure.reason, "Erro ao carregar os pedidos.")
        : null,
    );
  }, []);

  // Separados: uma consulta lenta de pedidos não pode esconder a vitrine.
  const reloadProducts = useCallback(() => {
    setLoadingProducts(true);
    void loadProducts().finally(() => setLoadingProducts(false));
  }, [loadProducts]);

  const reloadOrders = useCallback(() => {
    setLoadingOrders(true);
    void loadOrders().finally(() => setLoadingOrders(false));
  }, [loadOrders]);

  useEffect(reloadProducts, [reloadProducts]);
  useEffect(reloadOrders, [reloadOrders]);

  // O pagamento e o envio mudam fora daqui: voltar à aba busca o andamento atual.
  const firstLoad = useRef(true);
  useEffect(() => {
    if (!firstLoad.current && tab === "orders") void loadOrders();
    firstLoad.current = false;
  }, [tab, loadOrders]);

  useEffect(() => {
    document.title = TITLES[tab];
    // "Ver carrinho" perde o sentido quando a pessoa já saiu da vitrine.
    setNotice((current) => (current?.product ? null : current));
  }, [tab]);

  function addToCart(product: Product) {
    const existing = cart.find((item) => item.product.id === product.id);
    if ((existing?.quantity ?? 0) >= product.stock) return;
    setCart((current) =>
      existing
        ? current.map((item) =>
            item.product.id === product.id
              ? { ...item, quantity: Math.min(item.quantity + 1, product.stock) }
              : item,
          )
        : [...current, { product, quantity: 1 }],
    );
    notify({ type: "success", text: `${ptBR(product.name)} no carrinho.`, product });
  }

  function changeQuantity(productId: number, delta: number) {
    setCart((current) =>
      current.map((item) =>
        item.product.id === productId
          ? {
              ...item,
              quantity: Math.max(1, Math.min(item.product.stock, item.quantity + delta)),
            }
          : item,
      ),
    );
  }

  function removeFromCart(productId: number) {
    const removed = cart.find((item) => item.product.id === productId);
    setCart((current) => current.filter((item) => item.product.id !== productId));
    if (removed) notify({ type: "info", text: `${ptBR(removed.product.name)} saiu do carrinho.` });
  }

  async function handleCheckout() {
    if (busy) return;
    if (!cart.length) {
      notify({ type: "error", text: "Adicione produtos ao carrinho antes de finalizar." });
      return;
    }

    const purchase: Purchase = {
      customer_name: checkoutForm.customer_name.trim(),
      customer_email: checkoutForm.customer_email.trim(),
      address: checkoutForm.address.trim(),
      payment_method: checkoutForm.payment_method,
      items: cart.map((item) => ({
        product_id: item.product.id,
        quantity: item.quantity,
      })),
      expected_total: price.total,
    };
    const content = JSON.stringify(purchase);
    if (unanswered.current?.purchase !== content) {
      unanswered.current = { purchase: content, key: newKey() };
    }

    setBusy(true);
    notify({ type: "busy", text: "Enviando o pedido..." });
    try {
      const { tracking_code, ...order } = await api.checkout(purchase, unanswered.current.key);
      unanswered.current = null;
      saveCode(tracking_code);
      setCart([]);
      setLatestId(order.id);
      setOrders((current) => [order, ...current.filter((entry) => entry.id !== order.id)]);
      dismiss();
      goTo(hrefOf("orders"));
      void loadProducts();
    } catch (error) {
      if (isUncertain(error)) {
        notify({
          type: "error",
          text: "Não recebemos a confirmação. Tente de novo sem mudar o pedido: não há risco de comprar duas vezes.",
        });
      } else {
        unanswered.current = null;
        notify({ type: "error", text: explain(error, "Erro ao finalizar pedido.") });
        // A recusa costuma ser preço ou estoque que mudou: mostra os valores atuais.
        await loadProducts();
      }
    } finally {
      setBusy(false);
    }
  }

  /** Recoloca no carrinho os itens de um pedido recusado, dentro do estoque atual. */
  function rebuildCart(order: Order) {
    const items = order.items.flatMap((item) => {
      const product = products.find((entry) => entry.id === item.product_id);
      const quantity = Math.min(item.quantity, product?.stock ?? 0);
      return product && quantity > 0 ? [{ product, quantity }] : [];
    });
    if (!items.length) {
      notify({ type: "error", text: "Esses itens não têm mais estoque." });
      return;
    }
    const wanted = order.items.reduce((sum, item) => sum + item.quantity, 0);
    const placed = items.reduce((sum, item) => sum + item.quantity, 0);
    setCart(items);
    goTo(hrefOf("cart"));
    if (placed < wanted) {
      notify({ type: "info", text: "Parte dos itens não voltou por falta de estoque." });
    }
  }

  return (
    <>
      <a
        href="#conteudo"
        className="skip-link"
        onClick={(event) => {
          event.preventDefault();
          document.getElementById("conteudo")?.focus();
        }}
      >
        Pular para o conteúdo
      </a>
      <Header activeTab={tab} cartCount={units} orderCount={orders.length} />
      <Notice notice={notice} onDismiss={dismiss} />

      <main id="conteudo" tabIndex={-1}>
        {tab === "products" && (
          <ProductsPage
            products={products}
            cart={cart}
            subtotal={price.subtotal}
            loading={loadingProducts}
            error={productsError}
            onRetry={reloadProducts}
            onAdd={addToCart}
          />
        )}
        {tab === "cart" && (
          <CartPage
            cart={cart}
            price={price}
            form={checkoutForm}
            busy={busy}
            onFormChange={setCheckoutForm}
            onQuantityChange={changeQuantity}
            onRemove={removeFromCart}
            onCheckout={handleCheckout}
          />
        )}
        {tab === "orders" && (
          <OrdersPage
            orders={orders}
            latest={orders.find((order) => order.id === latestId) ?? null}
            loading={loadingOrders}
            error={ordersError}
            onRetry={reloadOrders}
            onRebuild={rebuildCart}
          />
        )}
      </main>
      <Footer />
    </>
  );
}

export default App;
