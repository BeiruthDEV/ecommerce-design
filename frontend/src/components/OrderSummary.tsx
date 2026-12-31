import { currency } from "../lib/format";
import type { CartPrice } from "../lib/pricing";

export function OrderSummary({ price }: { price: CartPrice }) {
  return (
    <dl className="num grid gap-2">
      <Row label="Subtotal" value={currency.format(price.subtotal)} />
      <Row label="Frete" value={price.shipping === 0 ? "Grátis" : currency.format(price.shipping)} />
      {price.discount > 0 && (
        <Row label="Desconto de 5%" value={`- ${currency.format(price.discount)}`} />
      )}
      <div className="mt-2 flex items-baseline justify-between gap-4 border-t border-[color:var(--rule)] pt-4">
        <dt className="text-lg font-semibold">Total</dt>
        <dd className="text-[clamp(1.75rem,2.6vw,2.5rem)] font-bold leading-none tracking-[-0.03em]">
          {currency.format(price.total)}
        </dd>
      </div>
    </dl>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4">
      <dt className="quiet">{label}</dt>
      <dd className="font-medium">{value}</dd>
    </div>
  );
}
