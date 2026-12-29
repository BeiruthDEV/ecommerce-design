import { currency, wholeCurrency } from "../lib/format";
import { DISCOUNT_FROM, DISCOUNT_RATE, FREE_SHIPPING_FROM, SHIPPING_FEE } from "../lib/pricing";

const POINT = FREE_SHIPPING_FROM / DISCOUNT_FROM;
const percent = `${Math.round(DISCOUNT_RATE * 100)}%`;

function statusOf(subtotal: number) {
  if (subtotal >= DISCOUNT_FROM) return `Frete grátis e ${percent} de desconto aplicados.`;
  if (subtotal >= FREE_SHIPPING_FROM) {
    return `Frete grátis. Faltam ${currency.format(DISCOUNT_FROM - subtotal)} para ${percent} de desconto.`;
  }
  if (subtotal > 0) return `Faltam ${currency.format(FREE_SHIPPING_FROM - subtotal)} para o frete grátis.`;
  return `Abaixo de ${wholeCurrency.format(FREE_SHIPPING_FROM)}, o frete custa ${currency.format(SHIPPING_FEE)}.`;
}

/** As duas regras de preço do backend em uma linha só, ligadas ao subtotal ao vivo. */
export function ShippingScale({ subtotal, compact = false }: { subtotal: number; compact?: boolean }) {
  const free = subtotal >= FREE_SHIPPING_FROM;
  const discounted = subtotal >= DISCOUNT_FROM;
  const fill = Math.min(1, subtotal / DISCOUNT_FROM);
  const dot = (on: boolean) =>
    `scale-dot absolute top-1/2 h-4 w-4 -translate-y-1/2 rounded-full border-2 ${
      on
        ? "border-[color:var(--ink)] bg-[color:var(--ink)]"
        : "border-[color:var(--field)] bg-[color:var(--surface)]"
    }`;

  return (
    <div className={compact ? "text-[0.9375rem] leading-tight" : "leading-tight"}>
      <p className={compact ? "num mb-4" : "num mb-7 text-xl font-medium leading-snug"}>{statusOf(subtotal)}</p>
      <div className="relative h-4" aria-hidden="true">
        <div className="absolute inset-x-0 top-1/2 h-[2px] -translate-y-1/2 bg-[color:var(--rule)]" />
        <div
          className="scale-fill absolute inset-x-0 top-1/2 -mt-[2px] h-[4px] bg-[color:var(--ink)]"
          style={{ transform: `scaleX(${fill})` }}
        />
        <span className={dot(free)} style={{ left: `calc(${POINT * 100}% - 8px)` }} />
        <span className={`${dot(discounted)} right-0`} />
      </div>
      <div className="relative mt-3 grid" style={{ gridTemplateColumns: `${POINT * 100}% 1fr` }}>
        <p className="quiet num">
          {compact ? "" : "Frete "}
          {currency.format(SHIPPING_FEE)}
        </p>
        <div className="relative max-[359px]:text-[0.8125rem]">
          <p className="num absolute left-0 -translate-x-1/2 whitespace-nowrap text-center">
            <span className="block font-semibold">{wholeCurrency.format(FREE_SHIPPING_FROM)}</span>
            <span className="quiet mt-1 block">Frete grátis</span>
          </p>
          <p className="num ml-auto max-w-[calc(100%-52px)] text-right sm:max-w-none">
            <span className="block font-semibold">{wholeCurrency.format(DISCOUNT_FROM)}</span>
            <span className="quiet mt-1 block">{percent} de desconto</span>
          </p>
        </div>
      </div>
    </div>
  );
}
