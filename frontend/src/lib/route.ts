import { useEffect, useLayoutEffect, useRef, useState, type MouseEvent } from "react";

import type { Tab } from "../types";

const HASHES: Record<Tab, string> = {
  products: "#/",
  cart: "#/carrinho",
  orders: "#/pedidos",
};

export const hrefOf = (tab: Tab) => HASHES[tab];
export const goTo = (hash: string) => {
  window.location.hash = hash;
};

function readTab(): Tab {
  const hash = window.location.hash;
  if (hash.startsWith("#/carrinho")) return "cart";
  if (hash.startsWith("#/pedidos")) return "orders";
  return "products";
}

/**
 * Rola suave até a âncora só quando a pessoa clica. No teclado e em movimento reduzido o salto é imediato:
 * uma regra global animaria a página a cada Tab.
 */
export function glide(event: MouseEvent) {
  if (event.detail === 0 || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const root = document.documentElement;
  root.style.scrollBehavior = "smooth";
  window.setTimeout(() => (root.style.scrollBehavior = ""), 100);
}

const jump = (top: number) => window.scrollTo({ top, behavior: "instant" });

/**
 * As três áreas viram endereços (#/, #/carrinho, #/pedidos) para o botão voltar funcionar.
 * Âncoras comuns, como #produtos, continuam sendo âncoras. Voltar devolve a rolagem de onde a pessoa saiu.
 */
export function useTab() {
  const [tab, setTab] = useState<Tab>(readTab);
  const offsets = useRef(new Map<string, number>());
  const entry = useRef("");
  const pending = useRef<{ top: number } | { anchor: string } | null>(null);

  useEffect(() => {
    window.history.scrollRestoration = "manual";
    const stamp = () => {
      const key = Math.random().toString(36).slice(2);
      window.history.replaceState({ key }, "");
      return key;
    };
    entry.current = window.history.state?.key ?? stamp();

    const onHashChange = () => {
      offsets.current.set(entry.current, window.scrollY);
      const known: string | undefined = window.history.state?.key;
      entry.current = known ?? stamp();
      const next = readTab();
      const hash = window.location.hash;
      pending.current =
        known !== undefined
          ? { top: offsets.current.get(known) ?? 0 }
          : hash.length > 1 && !hash.startsWith("#/")
            ? { anchor: hash.slice(1) }
            : { top: 0 };
      setTab((current) => {
        // Mesma área: âncoras rolam sozinhas; o resto é aplicado aqui.
        if (current === next && pending.current && "top" in pending.current) {
          window.scrollTo({ top: pending.current.top });
          pending.current = null;
        }
        return next;
      });
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  const first = useRef(true);
  useLayoutEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    const target = pending.current;
    pending.current = null;
    if (!target) return;
    if ("top" in target) jump(target.top);
    else document.getElementById(target.anchor)?.scrollIntoView({ behavior: "instant" });
  }, [tab]);

  return tab;
}
