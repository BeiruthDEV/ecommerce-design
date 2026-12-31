import { useEffect, useRef } from "react";

import { currency, formatDateTime, ptBR } from "../lib/format";
import { kindOf, type Kind } from "../lib/media";
import { methodName, paymentCode } from "../lib/order";
import type { Order } from "../types";
import { CopyCode } from "./CopyCode";
import { Pile } from "./Pile";

type OrderResultProps = {
  order: Order;
  onRebuild: (order: Order) => void;
};

/** O que aconteceu de verdade com o pedido que acabou de ser enviado, segundo a resposta da API. */
export function OrderResult({ order, onRebuild }: OrderResultProps) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus({ preventScroll: true }), [order.id]);

  const refused = order.payment_status === "recusado";
  const cancelled = order.status === "Cancelado";
  const paid = order.payment_status === "aprovado";
  const code = paymentCode(order);
  const kinds = order.items
    .map((item) => kindOf(item.product_name))
    .filter((kind): kind is Kind => kind !== null);

  return (
    <div className="grid items-end gap-10 lg:grid-cols-12 lg:gap-8">
      <div className="lg:col-span-7">
        <h1 ref={heading} tabIndex={-1} className="title h-section max-w-[14ch]">
          {refused
            ? "Pagamento recusado"
            : cancelled
              ? `Pedido ${order.id} cancelado`
              : paid
                ? `Pedido ${order.id} pago`
                : `Pedido ${order.id} criado`}
        </h1>
        <p className="quiet mt-5 max-w-[48ch] text-lg">
          {refused
            ? `${ptBR(order.payment_details)} O pedido ${order.id} ficou registrado como cancelado.`
            : cancelled
              ? "Este pedido não será entregue."
              : paid
                ? `Pagamento por ${methodName(order.payment_method)} aprovado. É uma simulação: nenhum valor foi cobrado.`
                : `Falta o pagamento por ${methodName(order.payment_method)}, até ${formatDateTime(order.reserved_until)}. O código é simulado e não movimenta dinheiro.`}
        </p>
        {code && (
          <div className="mt-7 max-w-[560px]">
            <CopyCode
              code={code}
              label={order.payment_method === "pix" ? "código Pix" : "linha digitável do boleto"}
            />
          </div>
        )}
        <p className="num mt-7 text-3xl font-bold leading-none tracking-[-0.03em]">
          {currency.format(order.total)}
        </p>
        {refused && (
          <button type="button" className="btn btn-buy mt-7" onClick={() => onRebuild(order)}>
            Montar de novo no carrinho
          </button>
        )}
      </div>
      <div
        className={`mx-auto w-full max-w-[420px] lg:col-span-5 lg:max-w-none ${cancelled ? "opacity-40 grayscale" : ""}`}
      >
        <Pile kinds={kinds} />
      </div>
    </div>
  );
}
