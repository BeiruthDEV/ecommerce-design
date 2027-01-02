import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";

import { CartItem as CartItemRow } from "../components/CartItem";
import { Field } from "../components/Field";
import { OrderSummary } from "../components/OrderSummary";
import { PaymentMethodCard } from "../components/PaymentMethodCard";
import { Pile } from "../components/Pile";
import { ShippingScale } from "../components/ShippingScale";
import { currency, plural } from "../lib/format";
import { kindOf, STACK_ORDER, type Kind } from "../lib/media";
import type { CartPrice } from "../lib/pricing";
import type { CartItem, CheckoutForm, PaymentMethod } from "../types";

type CartPageProps = {
  cart: CartItem[];
  price: CartPrice;
  form: CheckoutForm;
  busy: boolean;
  onFormChange: (form: CheckoutForm) => void;
  onQuantityChange: (productId: number, delta: number) => void;
  onRemove: (productId: number) => void;
  onCheckout: () => void;
};

type TextField = "customer_name" | "customer_email" | "address";
type Errors = Partial<Record<TextField, string>>;

const FIELDS: TextField[] = ["customer_name", "customer_email", "address"];
const METHODS: PaymentMethod[] = ["pix", "cartao", "boleto"];
const DEMO = {
  customer_name: "Maria Souza",
  customer_email: "maria@email.com",
  address: "Rua das Flores, 123",
};

/** Mesmos limites de backend/app/orders/schemas.py, com mensagens que dizem o que fazer. */
function validate(form: CheckoutForm): Errors {
  const errors: Errors = {};
  const name = form.customer_name.trim();
  const email = form.customer_email.trim();
  const address = form.address.trim();
  if (!name) errors.customer_name = "Escreva o nome de quem recebe.";
  else if (name.length < 2) errors.customer_name = "O nome precisa de pelo menos 2 letras.";
  else if (name.length > 120) errors.customer_name = "Use até 120 letras no nome.";
  if (!email) errors.customer_email = "Escreva um e-mail.";
  else if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) {
    errors.customer_email = "Confira o e-mail. Exemplo: nome@dominio.com";
  }
  if (!address) errors.address = "Escreva o endereço de entrega.";
  else if (address.length < 5) errors.address = "O endereço precisa de pelo menos 5 letras.";
  else if (address.length > 255) errors.address = "Use até 255 letras no endereço.";
  return errors;
}

export function CartPage({
  cart,
  price,
  form,
  busy,
  onFormChange,
  onQuantityChange,
  onRemove,
  onCheckout,
}: CartPageProps) {
  const [errors, setErrors] = useState<Errors>({});
  const inputs = useRef<Partial<Record<TextField, HTMLInputElement | null>>>({});
  const submit = useRef<HTMLButtonElement>(null);
  const [submitVisible, setSubmitVisible] = useState(true);
  const units = cart.reduce((sum, item) => sum + item.quantity, 0);
  const kinds = useMemo(
    () => cart.map((item) => kindOf(item.product.name)).filter((kind): kind is Kind => kind !== null),
    [cart],
  );
  const empty = cart.length === 0;

  // A barra fixa do celular some quando o botão do resumo já está na tela.
  useEffect(() => {
    if (!submit.current) return;
    const observer = new IntersectionObserver(([entry]) => setSubmitVisible(entry.isIntersecting));
    observer.observe(submit.current);
    return () => observer.disconnect();
  }, [empty]);

  function change(field: TextField, value: string) {
    const next = { ...form, [field]: value };
    onFormChange(next);
    // Só corrige em tempo real o que já foi apontado como erro.
    if (errors[field]) setErrors((current) => ({ ...current, [field]: validate(next)[field] }));
  }

  function leave(field: TextField) {
    if (form[field].trim()) setErrors((current) => ({ ...current, [field]: validate(form)[field] }));
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const found = validate(form);
    setErrors(found);
    const first = FIELDS.find((field) => found[field]);
    if (first) {
      const input = inputs.current[first];
      input?.focus({ preventScroll: true });
      input?.scrollIntoView({ block: "center" });
      return;
    }
    onCheckout();
  }

  const fieldProps = (field: TextField) => ({
    id: field,
    ref: (node: HTMLInputElement | null) => {
      inputs.current[field] = node;
    },
    value: form[field],
    error: errors[field],
    onChange: (value: string) => change(field, value),
    onBlur: () => leave(field),
    required: true,
  });

  if (empty) {
    return (
      <section className="on-green relative flex min-h-[100svh] flex-col justify-end overflow-hidden pb-14 pt-28 md:pb-20">
        <div className="pointer-events-none absolute left-1/2 top-[88px] w-[min(150vw,68rem)] -translate-x-1/2 opacity-[0.16] grayscale md:left-auto md:right-[-8vw] md:top-[10svh] md:w-[62vw] md:translate-x-0">
          <Pile kinds={STACK_ORDER} />
        </div>
        <div className="frame relative">
          <h1 className="title h-section max-w-[12ch]">Nada na pilha ainda</h1>
          <p className="quiet mt-5 max-w-[38ch] text-lg">
            As peças que você escolher aparecem aqui, montadas uma sobre a outra.
          </p>
          <a href="#produtos" className="btn btn-buy mt-8">
            Escolher peças
          </a>
        </div>
      </section>
    );
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="cart-grid" aria-busy={busy}>
      <div className="on-light cart-sheet">
        <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2 pb-8">
          <h1 className="title h-section">Seu setup</h1>
          <p className="quiet num text-lg">{plural(units, "unidade", "unidades")}</p>
        </div>

        <h2 className="sr-only">Itens</h2>
        <ul className="border-b border-[color:var(--rule)]">
          {cart.map((item) => (
            <CartItemRow
              key={item.product.id}
              item={item}
              onQuantityChange={onQuantityChange}
              onRemove={onRemove}
            />
          ))}
        </ul>
        <a href="#produtos" className="link mt-4 inline-flex min-h-[44px] items-center font-medium">
          Adicionar mais peças
        </a>

        <section className="mt-14 md:mt-20" aria-labelledby="entrega-title">
          <div className="mb-7 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2">
            <h2 id="entrega-title" className="title text-[clamp(1.75rem,2.8vw,2.5rem)]">
              Entrega
            </h2>
            <button
              type="button"
              className="link min-h-[44px] text-note font-medium"
              onClick={() => {
                onFormChange({ ...form, ...DEMO });
                setErrors({});
              }}
            >
              Preencher com dados de demonstração
            </button>
          </div>
          <p className="quiet mb-6">
            Loja de demonstração. Use dados inventados: o que você digitar fica gravado.
          </p>
          <div className="grid gap-6 sm:grid-cols-2">
            <Field {...fieldProps("customer_name")} label="Nome" autoComplete="name" />
            <Field
              {...fieldProps("customer_email")}
              label="E-mail"
              type="email"
              inputMode="email"
              autoComplete="email"
            />
            <div className="sm:col-span-2">
              <Field {...fieldProps("address")} label="Endereço" autoComplete="street-address" />
            </div>
          </div>
        </section>

        <fieldset className="mt-14 md:mt-20">
          <legend className="title mb-6 text-[clamp(1.75rem,2.8vw,2.5rem)]">Pagamento</legend>
          {METHODS.map((method) => (
            <PaymentMethodCard
              key={method}
              method={method}
              total={price.total}
              selected={form.payment_method === method}
              onSelect={(payment_method) => onFormChange({ ...form, payment_method })}
            />
          ))}
        </fieldset>
      </div>

      <aside className="on-green cart-side" aria-label="Resumo do pedido">
        <div className="cart-side-inner">
          <div className="cart-pile">
            <Pile kinds={kinds} live />
          </div>
          <div>
            <div className="mb-7 border-b border-[color:var(--rule)] pb-6">
              <ShippingScale subtotal={price.subtotal} compact />
            </div>
            <OrderSummary price={price} />
            <button ref={submit} type="submit" className="btn btn-buy mt-6 w-full" disabled={busy}>
              {busy ? "Enviando..." : "Finalizar pedido"}
            </button>
            <p className="quiet mt-3 text-center text-note leading-snug">
              Pagamento simulado. Nada será cobrado.
            </p>
          </div>
        </div>
      </aside>

      <div className="cart-bar on-green" data-open={!submitVisible}>
        <p className="num leading-tight">
          <span className="quiet block text-fine">Total</span>
          <span className="text-xl font-semibold tracking-[-0.02em]">{currency.format(price.total)}</span>
        </p>
        <button type="submit" className="btn btn-buy" disabled={busy}>
          {busy ? "Enviando..." : "Finalizar pedido"}
        </button>
      </div>
    </form>
  );
}
