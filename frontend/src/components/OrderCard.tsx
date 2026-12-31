import { useId } from "react";

import { currency, formatDateTime, ptBR } from "../lib/format";
import { kindOf, type Kind } from "../lib/media";
import { methodName, paymentCode, paymentStatus, STEPS } from "../lib/order";
import type { Order } from "../types";
import { Pile } from "./Pile";

type OrderCardProps = {
  order: Order;
};

export function OrderCard({ order }: OrderCardProps) {
  const id = useId();
  const kinds = order.items
    .map((item) => kindOf(item.product_name))
    .filter((kind): kind is Kind => kind !== null);
  const code = paymentCode(order);

  return (
    <article
      className="border-t border-[color:var(--rule)] py-8 md:py-10"
      aria-labelledby={`${id}-title`}
    >
      <div className="grid gap-x-8 gap-y-6 md:grid-cols-[176px_1fr]">
        <div className="on-green self-start rounded-[var(--radius)] p-3 max-md:w-[132px] md:p-4">
          <Pile kinds={kinds} />
        </div>

        <div className="min-w-0">
          <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
            <div>
              <h3 id={`${id}-title`} className="title text-price">
                Pedido {order.id}
              </h3>
              <p className="quiet num mt-2 leading-tight">{formatDateTime(order.created_at)}</p>
            </div>
            <p className="num text-price font-bold leading-none tracking-[-0.03em]">
              {currency.format(order.total)}
            </p>
          </div>

          <div className="mt-7">
            <StatusTrack status={order.status} />
          </div>

          <ul className="num mt-8">
            {order.items.map((item) => (
              <li
                key={item.id}
                className="flex items-baseline justify-between gap-4 border-t border-[color:var(--rule)] py-2.5"
              >
                <span>
                  <span className="quiet">{item.quantity} x </span>
                  <span className="font-semibold">{ptBR(item.product_name)}</span>
                </span>
                <span>{currency.format(item.unit_price * item.quantity)}</span>
              </li>
            ))}
            <li className="quiet flex flex-wrap justify-between gap-x-6 border-t border-[color:var(--rule)] pt-2.5 text-note">
              <span>Frete: {order.shipping === 0 ? "grátis" : currency.format(order.shipping)}</span>
              {order.discount > 0 && <span>Desconto: {currency.format(order.discount)}</span>}
            </li>
          </ul>

          <dl className="mt-6 grid gap-x-8 gap-y-4 text-note leading-snug sm:grid-cols-2">
            <div>
              <dt className="quiet">Pagamento simulado</dt>
              <dd className="num mt-1 break-words font-medium">
                {methodName(order.payment_method)}, {paymentStatus(order)}
                {code && (
                  <span className="mt-0.5 block font-normal">
                    {code}
                    <br />
                    Pague até {formatDateTime(order.reserved_until)}
                  </span>
                )}
                {order.payment_status === "recusado" && (
                  <span className="mt-0.5 block font-normal">{ptBR(order.payment_details)}</span>
                )}
              </dd>
            </div>
            {order.refunds.length > 0 && (
              <div>
                <dt className="quiet">Estorno</dt>
                {order.refunds.map((refund) => (
                  <dd key={refund.created_at} className="num mt-1 font-medium">
                    {currency.format(refund.amount)},{" "}
                    {refund.done_at ? `feito em ${formatDateTime(refund.done_at)}` : "em andamento"}
                  </dd>
                ))}
              </div>
            )}
          </dl>
        </div>
      </div>
    </article>
  );
}

const PICKING = "Em separacao";

function StatusTrack({ status }: { status: string }) {
  if (status === "Cancelado") {
    return <p className="alert-text text-lg font-semibold leading-tight">Cancelado</p>;
  }
  if (!STEPS.includes(status) && status !== PICKING) {
    return <p className="text-lg font-semibold leading-tight">{ptBR(status)}</p>;
  }
  // A separação é opcional: em vez de um passo que alguns pedidos pulam, troca o nome de "Pago".
  const current = STEPS.indexOf(status === PICKING ? "Pago" : status);
  return (
    <ol className="track text-note leading-tight" aria-label={`Status: ${ptBR(status)}`}>
      {STEPS.map((step, index) => (
        <li
          key={step}
          data-done={index <= current}
          data-passed={index < current}
          aria-current={index === current ? "step" : undefined}
          className={index === current ? "font-semibold" : "quiet"}
        >
          {index === current ? ptBR(status) : step}
        </li>
      ))}
    </ol>
  );
}
