import { Check, Plus } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { ptBR } from "../lib/format";
import type { Product } from "../types";

type AddButtonProps = {
  product: Product;
  inCart: number;
  onAdd: (product: Product) => void;
  /** "round" mostra só o ícone; o nome acessível continua completo. */
  shape?: "full" | "round";
  className?: string;
  tabIndex?: number;
};

export function AddButton({
  product,
  inCart,
  onAdd,
  shape = "full",
  className = "",
  tabIndex,
}: AddButtonProps) {
  const [confirming, setConfirming] = useState(false);
  const timer = useRef(0);
  useEffect(() => () => window.clearTimeout(timer.current), []);

  const soldOut = product.stock <= 0;
  const atLimit = !soldOut && inCart >= product.stock;
  const blocked = soldOut || atLimit;

  function handleClick() {
    onAdd(product);
    setConfirming(true);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setConfirming(false), 1400);
  }

  const status = soldOut ? "Indisponível" : "Limite no carrinho";
  const name = ptBR(product.name);

  if (shape === "round") {
    return (
      <button
        type="button"
        className={`btn btn-buy btn-round ${className}`}
        disabled={blocked && !confirming}
        onClick={handleClick}
        tabIndex={tabIndex}
        aria-label={blocked ? `${name}: ${status.toLowerCase()}` : `Adicionar ${name} ao carrinho`}
      >
        <span className="swap" aria-hidden="true">
          <span data-on={!confirming} data-leave="up">
            <Plus size={20} strokeWidth={2.4} />
          </span>
          <span data-on={confirming}>
            <Check size={20} strokeWidth={2.6} />
          </span>
        </span>
      </button>
    );
  }

  return (
    <button
      type="button"
      className={`btn btn-buy ${className}`}
      disabled={blocked && !confirming}
      onClick={blocked ? undefined : handleClick}
      aria-label={blocked ? `${name}: ${status.toLowerCase()}` : `Adicionar ${name} ao carrinho`}
    >
      <span className="swap" aria-hidden="true">
        <span data-on={!confirming} data-leave="up">
          {blocked ? (
            status
          ) : (
            <>
              <Plus size={18} strokeWidth={2.4} />
              <span>
                Adicionar<span className="max-sm:hidden"> ao carrinho</span>
              </span>
            </>
          )}
        </span>
        <span data-on={confirming}>
          <Check size={18} strokeWidth={2.6} />
          Adicionado
        </span>
      </span>
    </button>
  );
}
