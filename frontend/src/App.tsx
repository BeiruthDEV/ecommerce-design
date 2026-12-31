import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { api, ConnectionError } from "./api/client";
import { Footer } from "./components/Footer";
import { Header } from "./components/Header";
import { Notice } from "./components/Notice";
import { ptBR } from "./lib/format";
import { priceCart } from "./lib/pricing";
import { goTo, hrefOf, useTab } from "./lib/route";
import { CartPage } from "./pages/CartPage";
import { OrdersPage } from "./pages/OrdersPage";
import { ProductsPage } from "./pages/ProductsPage";
import type {
  CartItem,
  CheckoutForm,
  Notice as NoticeType,
  Notification,
  Order,
  Product,
} from "./types";

const TITLES = {
  products: "Design Shop | Monte o seu setup",
  cart: "Carrinho | Design Shop",
  orders: "Pedidos | Design Shop",
};

const explain = (error: unknown, fallback: string) =>
  error instanceof ConnectionError
    ? `${error.message} Verifique se o backend está rodando.`
    : error instanceof Error
      ? ptBR(error.message)
      : fallback;

function App() {
  const tab = useTab();
  const [products, setProducts] = useState<Product[]>([]);
  const [cart, setCart] = useState<CartItem[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [loading, setLoading] = useState(true);
  const [productsError, setProductsError] = useState<string | null>(null);
  const [ordersError, setOrdersError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<NoticeType | null>(null);
  const [latestOrder, setLatestOrder] = useState<Order | null>(null);
  const [checkoutForm, setCheckoutForm] = useState<CheckoutForm>({
    customer_name: "",
    customer_email: "",
    address: "",
    payment_method: "pix",
  });
  const noticeId = useRef(0);

  const price = useMemo(() => priceCart(cart), [cart]);
  const units = cart.reduce((sum, item) => sum + item.quantity, 0);

  const notify = useCallback((next: Omit<NoticeType, "id">) => {
    noticeId.current += 1;
    setNotice({ ...next, id: noticeId.current });
  }, []);
  const dismiss = useCallback(() => setNotice(null), []);

  /** Cada lista falha sozinha: pedidos fora do ar não apagam o catálogo. Devolve se tudo chegou. */
  const loadData = useCallback(async () => {
    const [productData, orderData, notificationData] = await Promise.allSettled([
      api.listProducts(),
      api.listOrders(),
      api.listNotifications(),
    ]);
    if (productData.status === "fulfilled") {
      const fresh = productData.value;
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
    } else {
      setProductsError(explain(productData.reason, "Erro ao carregar os produtos."));
    }
    if (orderData.status === "fulfilled") {
      setOrders(orderData.value);
      setOrdersError(null);
    } else {
      setOrdersError(explain(orderData.reason, "Erro ao carregar os pedidos."));
    }
    if (notificationData.status === "fulfilled") setNotifications(notificationData.value);
    return [productData, orderData, notificationData].every(({ status }) => status === "fulfilled");
  }, []);

  const reload = useCallback(() => {
    setLoading(true);
    void loadData().finally(() => setLoading(false));
  }, [loadData]);

  useEffect(reload, [reload]);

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

    setBusy(true);
    notify({ type: "busy", text: "Enviando o pedido..." });
    let order: Order;
    try {
      order = await api.checkout({
        customer_name: checkoutForm.customer_name.trim(),
        customer_email: checkoutForm.customer_email.trim(),
        address: checkoutForm.address.trim(),
        payment_method: checkoutForm.payment_method,
        items: cart.map((item) => ({
          product_id: item.product.id,
          quantity: item.quantity,
        })),
      });
    } catch (error) {
      notify({ type: "error", text: explain(error, "Erro ao finalizar pedido.") });
      setBusy(false);
      return;
    }

    // Daqui em diante o pedido existe: falhar ao atualizar as listas não pode parecer falha na compra.
    setCart([]);
    setLatestOrder(order);
    setOrders((current) => [order, ...current.filter((entry) => entry.id !== order.id)]);
    dismiss();
    goTo(hrefOf("orders"));
    const complete = await loadData();
    if (!complete) {
      notify({
        type: "error",
        text: `O pedido ${order.id} foi criado, mas não deu para atualizar as listas agora.`,
      });
    }
    setBusy(false);
  }

  async function updateStatus(orderId: number, status: string) {
    if (busy) return;
    setBusy(true);
    notify({ type: "busy", text: "Atualizando o status..." });
    try {
      const updated = await api.updateOrderStatus(orderId, status);
      setOrders((current) => current.map((order) => (order.id === orderId ? updated : order)));
      setLatestOrder((current) => (current?.id === orderId ? null : current));
      const complete = await loadData();
      notify(
        complete
          ? { type: "success", text: `Pedido ${orderId}: ${status}. Avisos gerados pelo Observer.` }
          : { type: "error", text: `Pedido ${orderId}: ${status}. As listas não atualizaram.` },
      );
    } catch (error) {
      notify({ type: "error", text: explain(error, "Erro ao atualizar status.") });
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
            loading={loading}
            error={productsError}
            onRetry={reload}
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
            notifications={notifications}
            latest={latestOrder}
            loading={loading}
            error={ordersError}
            busy={busy}
            onRetry={reload}
            onStatusChange={updateStatus}
            onRebuild={rebuildCart}
          />
        )}
      </main>
      <Footer />
    </>
  );
}

export default App;
