import type { Order } from "../types";
import { ptBR } from "./format";

export const STEPS = ["Pendente", "Pago", "Enviado", "Entregue"];

const METHODS: Record<string, string> = { cartao: "Cartão", pix: "Pix", boleto: "Boleto" };
export const methodName = (method: string) => METHODS[method] ?? ptBR(method);

const PAYMENTS: Record<string, string> = {
  estorno_pendente: "estorno em andamento",
};
export const paymentStatus = (order: Order) =>
  PAYMENTS[order.payment_status] ?? ptBR(order.payment_status);

/** Código Pix ou linha digitável, só enquanto ainda dá para pagar. */
export function paymentCode(order: Order) {
  if (order.status !== "Pendente") return null;
  return /(PIX-\S+|\d{5}\.\d{4} .+)$/.exec(order.payment_details)?.[1] ?? null;
}
