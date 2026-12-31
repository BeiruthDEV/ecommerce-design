import type { Order } from "../types";
import { ptBR } from "./format";

export const STATUSES = ["Pendente", "Pago", "Enviado", "Entregue", "Cancelado"];
export const STEPS = STATUSES.slice(0, 4);

const METHODS: Record<string, string> = { cartao: "Cartão", pix: "Pix", boleto: "Boleto" };
export const methodName = (method: string) => METHODS[method] ?? ptBR(method);

/** Separa o código Pix ou a linha digitável do texto que o backend devolve junto. */
export function paymentCode(order: Order) {
  return /(PIX-\S+|\d{5}\.\d{4} .+)$/.exec(order.payment_details)?.[1] ?? null;
}
