import type { CartItem } from "../types";

/** Espelho das regras de backend/app/orders/checkout.py. O valor cobrado é sempre o da API. */
export const SHIPPING_FEE = 39.9;
export const FREE_SHIPPING_FROM = 3000;
export const DISCOUNT_FROM = 5000;
export const DISCOUNT_RATE = 0.05;
/** CREDIT_CARD_LIMIT_CENTS, em backend/gateway_sim/main.py */
export const CARD_LIMIT = 12000;

const cents = (value: number) => Math.round(value * 100);

export function priceCart(cart: CartItem[]) {
  // Em centavos: somar 0.1 + 0.2 em reais daria um total diferente do da API.
  const subtotal = cart.reduce((sum, item) => sum + cents(item.product.price) * item.quantity, 0);
  const shipping = subtotal === 0 || subtotal >= cents(FREE_SHIPPING_FROM) ? 0 : cents(SHIPPING_FEE);
  // Divide por último, para meio centavo exato subir, como na API.
  const discount =
    subtotal >= cents(DISCOUNT_FROM) ? Math.round((subtotal * cents(DISCOUNT_RATE)) / 100) : 0;
  return {
    subtotal: subtotal / 100,
    shipping: shipping / 100,
    discount: discount / 100,
    total: (subtotal + shipping - discount) / 100,
  };
}

export type CartPrice = ReturnType<typeof priceCart>;
