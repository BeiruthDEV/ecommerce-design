import { useId } from "react";

import { currency, formatDateTime, ptBR } from "../lib/format";
import { kindOf, type Kind } from "../lib/media";
import { methodName, paymentCode, STATUSES, STEPS } from "../lib/order";
import type { Order } from "../types";
import { Pile } from "./Pile";

type OrderCardProps = {
  order: Order;
  busy: boolean;
  onStatusChange: (orderId: number, status: string) => void;
};

export function OrderCard({ order, busy, onStatusChange }: OrderCardProps) {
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
              <h3 id={`${id}-title`} className="title text-[1.75rem]">
                Pedido {order.id}
              </h3>
              <p className="quiet num mt-2 leading-tight">{formatDateTime(order.created_at)}</p>
            </div>
            <p className="num text-[1.75rem] font-bold leading-none tracking-[-0.03em]">
              {currency.format(order.total)}
            </p>
          </div>

          <div className="mt-7 grid gap-x-8 gap-y-5 sm:grid-cols-[1fr_auto] sm:items-end">
            <StatusTrack status={order.status} />
            <label className="flex items-center gap-3 sm:block">
              <span className="quiet block text-[0.875rem] leading-tight sm:mb-1.5">Mudar status</span>
              <select
                className="select"
                value={order.status}
                disabled={busy}
                aria-label={`Mudar status do pedido ${order.id}`}
                onChange={(event) => onStatusChange(order.id, event.target.value)}
              >
                {STATUSES.map((status) => (
                  <option key={status} value={status}>
                    {status}
                  </option>
                ))}
              </select>
            </label>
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
            <li className="quiet flex flex-wrap justify-between gap-x-6 border-t border-[color:var(--rule)] pt-2.5 text-[0.9375rem]">
              <span>Frete: {order.shipping === 0 ? "grátis" : currency.format(order.shipping)}</span>
              {order.discount > 0 && <span>Desconto: {currency.format(order.discount)}</span>}
            </li>
          </ul>

          <dl className="mt-6 grid gap-x-8 gap-y-4 text-[0.9375rem] leading-snug sm:grid-cols-2">
            <div>
              <dt className="quiet">Pagamento simulado</dt>
              <dd className="num mt-1 break-words font-medium">
                {methodName(order.payment_method)}, {ptBR(order.payment_status)}
                <span className="mt-0.5 block font-normal">{code ?? ptBR(order.payment_details)}</span>
              </dd>
            </div>
            <div>
              <dt className="quiet">Entrega</dt>
              <dd className="mt-1 break-words font-medium">
                {order.customer_name}
                <span className="mt-0.5 block font-normal">
                  {order.address}
                  <br />
                  {order.customer_email}
                </span>
              </dd>
            </div>
          </dl>
        </div>
      </div>
    </article>
  );
}

function StatusTrack({ status }: { status: string }) {
  if (status === "Cancelado") {
    return <p className="alert-text text-lg font-semibold leading-tight">Cancelado</p>;
  }
  const current = STEPS.indexOf(status);
  return (
    <ol className="track text-[0.875rem] leading-tight sm:text-[0.9375rem]" aria-label={`Status: ${status}`}>
      {STEPS.map((step, index) => (
        <li
          key={step}
          data-done={index <= current}
          data-passed={index < current}
          aria-current={index === current ? "step" : undefined}
          className={index === current ? "font-semibold" : "quiet"}
        >
          {step}
        </li>
      ))}
    </ol>
  );
}
