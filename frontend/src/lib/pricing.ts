import type { CartItem } from "../types";

/** Espelho das regras de backend/app/patterns/facade/checkout_facade.py. O valor cobrado é sempre o da API. */
export const SHIPPING_FEE = 39.9;
export const FREE_SHIPPING_FROM = 3000;
export const DISCOUNT_FROM = 5000;
export const DISCOUNT_RATE = 0.05;
/** backend/app/patterns/strategy/credit_card_payment.py */
export const CARD_LIMIT = 12000;

export function priceCart(cart: CartItem[]) {
  const subtotal = cart.reduce((sum, item) => sum + item.product.price * item.quantity, 0);
  const shipping = subtotal === 0 || subtotal >= FREE_SHIPPING_FROM ? 0 : SHIPPING_FEE;
  const discount = subtotal >= DISCOUNT_FROM ? subtotal * DISCOUNT_RATE : 0;
  return { subtotal, shipping, discount, total: subtotal + shipping - discount };
}

export type CartPrice = ReturnType<typeof priceCart>;
