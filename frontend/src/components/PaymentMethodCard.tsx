import { currency } from "../lib/format";
import { CARD_LIMIT } from "../lib/pricing";
import type { PaymentMethod } from "../types";

type PaymentMethodCardProps = {
  method: PaymentMethod;
  selected: boolean;
  total: number;
  onSelect: (method: PaymentMethod) => void;
};

const OPTIONS: Record<PaymentMethod, { title: string; description: string }> = {
  pix: { title: "Pix", description: "Código simulado. O pedido fica pendente." },
  cartao: {
    title: "Cartão",
    description: `Aprovação simulada na hora, até ${currency.format(CARD_LIMIT)}.`,
  },
  boleto: { title: "Boleto", description: "Linha digitável simulada. O pedido fica pendente." },
};

export function PaymentMethodCard({ method, selected, total, onSelect }: PaymentMethodCardProps) {
  const { title, description } = OPTIONS[method];
  const refused = method === "cartao" && total > CARD_LIMIT;

  return (
    <label className="pay-option">
      <input
        type="radio"
        name="payment_method"
        value={method}
        checked={selected}
        onChange={() => onSelect(method)}
        className="pay-radio"
        aria-describedby={`pagamento-${method}`}
      />
      <span>
        <span className="block text-lg font-semibold leading-snug">{title}</span>
        <span id={`pagamento-${method}`} className="quiet block text-[0.9375rem] leading-snug">
          {description}
          {refused && (
            <span className="alert-text mt-1 block font-medium">
              Este total passa do limite: o cartão será recusado.
            </span>
          )}
        </span>
      </span>
    </label>
  );
}
