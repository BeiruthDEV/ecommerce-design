import { hrefOf } from "../lib/route";
import type { Tab } from "../types";

type HeaderProps = {
  activeTab: Tab;
  cartCount: number;
  orderCount: number;
};

export function Header({ activeTab, cartCount, orderCount }: HeaderProps) {
  return (
    <header>
      <nav className="nav" aria-label="Principal">
        <a
          href={hrefOf("products")}
          className="mr-auto inline-flex min-h-[44px] items-center whitespace-nowrap rounded-full text-[1.0625rem] font-extrabold tracking-[-0.045em] max-[359px]:text-[0.9375rem]"
        >
          Design Shop
        </a>
        <a
          href="#produtos"
          className="nav-link hidden sm:inline-flex"
          aria-current={activeTab === "products" ? "page" : undefined}
        >
          Produtos
        </a>
        <a
          href={hrefOf("orders")}
          className="nav-link"
          aria-current={activeTab === "orders" ? "page" : undefined}
          aria-label={orderCount > 0 ? `Pedidos, ${orderCount} no histórico` : "Pedidos"}
        >
          Pedidos
        </a>
        <a
          href={hrefOf("cart")}
          className="nav-cart"
          aria-current={activeTab === "cart" ? "page" : undefined}
          aria-label={
            cartCount === 0
              ? "Carrinho, vazio"
              : `Carrinho, ${cartCount} ${cartCount === 1 ? "unidade" : "unidades"}`
          }
        >
          Carrinho
          {cartCount > 0 && (
            <span key={cartCount} className="nav-count num" aria-hidden="true">
              {cartCount}
            </span>
          )}
        </a>
      </nav>
    </header>
  );
}
