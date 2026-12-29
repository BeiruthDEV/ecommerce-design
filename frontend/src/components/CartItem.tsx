import { Minus, Plus, X } from "lucide-react";

import { currency, ptBR } from "../lib/format";
import type { CartItem as CartItemType } from "../types";
import { Thumb } from "./Thumb";

type CartItemProps = {
  item: CartItemType;
  onQuantityChange: (productId: number, delta: number) => void;
  onRemove: (productId: number) => void;
};

export function CartItem({ item, onQuantityChange, onRemove }: CartItemProps) {
  const { product, quantity } = item;
  const name = ptBR(product.name);
  const atLimit = quantity >= product.stock;

  return (
    <li className="grid grid-cols-[84px_1fr_44px] items-center gap-x-4 border-t border-[color:var(--rule)] py-5 sm:grid-cols-[104px_1fr_auto_132px_44px] sm:gap-x-6">
      <Thumb
        product={product}
        className="row-span-2 h-[72px] self-start sm:row-span-1 sm:h-20 sm:self-center"
      />

      <div className="min-w-0">
        <h3 className="text-xl font-semibold leading-tight tracking-[-0.02em]">{name}</h3>
        <p className="quiet num mt-1 text-[0.9375rem] leading-tight">
          {currency.format(product.price)} cada
        </p>
      </div>

      <div className="col-start-2 row-start-2 mt-3 sm:col-start-auto sm:row-start-auto sm:mt-0">
        <div className="inline-flex items-center rounded-full border border-[color:var(--field)]">
          <button
            type="button"
            className="stepper"
            onClick={() => onQuantityChange(product.id, -1)}
            disabled={quantity <= 1}
            aria-label={`Diminuir quantidade de ${name}`}
          >
            <Minus size={16} strokeWidth={2.4} aria-hidden="true" />
          </button>
          <span className="num min-w-6 text-center font-semibold" aria-live="polite">
            <span className="sr-only">Quantidade: </span>
            {quantity}
          </span>
          <button
            type="button"
            className="stepper"
            onClick={() => onQuantityChange(product.id, 1)}
            disabled={atLimit}
            aria-label={`Aumentar quantidade de ${name}`}
          >
            <Plus size={16} strokeWidth={2.4} aria-hidden="true" />
          </button>
        </div>
        {atLimit && (
          <p className="quiet mt-1.5 text-[0.8125rem] leading-tight">Máximo em estoque: {product.stock}</p>
        )}
      </div>

      <strong className="num col-span-2 col-start-2 row-start-3 mt-3 text-xl font-bold leading-none tracking-[-0.02em] sm:col-span-1 sm:col-start-auto sm:row-start-auto sm:mt-0 sm:text-right">
        {currency.format(product.price * quantity)}
      </strong>

      <button
        type="button"
        className="stepper col-start-3 row-start-1 self-start sm:col-start-auto sm:row-start-auto sm:self-center"
        onClick={() => onRemove(product.id)}
        aria-label={`Remover ${name} do carrinho`}
      >
        <X size={18} strokeWidth={2.2} aria-hidden="true" />
      </button>
    </li>
  );
}
