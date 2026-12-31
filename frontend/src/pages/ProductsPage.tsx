import { useMemo, useState } from "react";

import { CompareTable } from "../components/CompareTable";
import { EmptyState } from "../components/EmptyState";
import { HeadsetFilm, readFeatures } from "../components/HeadsetFilm";
import { Hero } from "../components/Hero";
import { LoadingState } from "../components/LoadingState";
import { BleedTile, TallTile, WideTile } from "../components/ProductTile";
import { ShippingScale } from "../components/ShippingScale";
import { currency } from "../lib/format";
import { kindOf, STAGES } from "../lib/media";
import { CARD_LIMIT } from "../lib/pricing";
import { hrefOf } from "../lib/route";
import type { CartItem, Product } from "../types";

type ProductsPageProps = {
  products: Product[];
  cart: CartItem[];
  subtotal: number;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  onAdd: (product: Product) => void;
};

/** Pares largo + alto, cena de borda a borda entre eles, e o que não tiver cena própria no fim. */
function arrange(products: Product[]) {
  const shaped = (shape: "wide" | "tall" | "bleed") =>
    products.filter((product) => {
      const kind = kindOf(product.name);
      return kind !== null && STAGES[kind].shape === shape;
    });
  const wide = shaped("wide");
  const tall = shaped("tall");
  const pairs = Array.from({ length: Math.max(wide.length, tall.length) }, (_, index) => ({
    wide: wide[index],
    tall: tall[index],
  }));
  return {
    pairs,
    bleed: shaped("bleed"),
    others: products.filter((product) => kindOf(product.name) === null),
  };
}

const PAYMENTS = [
  {
    name: "Cartão",
    text: `Aprovação simulada na hora. Totais acima de ${currency.format(CARD_LIMIT)} são recusados pela regra de limite.`,
  },
  { name: "Pix", text: "Gera um código simulado e o pedido fica pendente." },
  { name: "Boleto", text: "Emite uma linha digitável simulada e o pedido fica pendente." },
];

export function ProductsPage({
  products,
  cart,
  subtotal,
  loading,
  error,
  onRetry,
  onAdd,
}: ProductsPageProps) {
  const [comparing, setComparing] = useState(false);
  const { pairs, bleed, others } = useMemo(() => arrange(products), [products]);
  const quantityOf = (productId: number) =>
    cart.find((item) => item.product.id === productId)?.quantity ?? 0;
  const tile = (product: Product) => ({ product, inCart: quantityOf(product.id), onAdd });

  const headset = products.find((product) => kindOf(product.name) === "headset");
  const features = headset ? readFeatures(headset.description) : null;

  return (
    <>
      <Hero products={products} quantityOf={quantityOf} onAdd={onAdd} />

      <section id="produtos" className="on-light pb-24 pt-20 md:pb-36 md:pt-28" aria-labelledby="produtos-title">
        <div className="frame mb-10 flex flex-col gap-6 md:mb-14 md:flex-row md:items-end md:justify-between">
          <h2 id="produtos-title" className="title h-section max-w-[12ch]">
            Escolha as peças
          </h2>
          {products.length > 1 && (
            <div
              className="segmented self-start md:self-end"
              data-second={comparing}
              role="group"
              aria-label="Como ver os produtos"
            >
              <button type="button" aria-pressed={!comparing} onClick={() => setComparing(false)}>
                Vitrine
              </button>
              <button type="button" aria-pressed={comparing} onClick={() => setComparing(true)}>
                Comparar
              </button>
            </div>
          )}
        </div>

        {loading ? (
          <LoadingState />
        ) : error ? (
          <div className="frame" role="alert">
            <EmptyState
              title="Os produtos não carregaram"
              description={error}
              action={
                <button type="button" className="btn btn-buy" onClick={onRetry}>
                  Tentar de novo
                </button>
              }
            />
          </div>
        ) : products.length === 0 ? (
          <div className="frame">
            <EmptyState
              title="Nenhum produto cadastrado"
              description="A API respondeu, mas o catálogo está vazio. Rode o seed do backend para preencher a loja."
              action={
                <button type="button" className="btn btn-line" onClick={onRetry}>
                  Verificar de novo
                </button>
              }
            />
          </div>
        ) : comparing ? (
          <div className="frame">
            <CompareTable products={products} quantityOf={quantityOf} onAdd={onAdd} />
          </div>
        ) : (
          <div className="grid gap-y-16 md:gap-y-28">
            {pairs.map(({ wide, tall }, index) => {
              const wideTile = wide && (
                <div key="wide" className={tall ? "lg:col-span-8" : "lg:col-span-12 lg:min-h-[640px]"}>
                  <WideTile {...tile(wide)} />
                </div>
              );
              const tallTile = tall && (
                <div key="tall" className="lg:col-span-4">
                  <TallTile {...tile(tall)} />
                </div>
              );
              return (
                <div key={wide?.id ?? tall?.id} className="contents">
                  <div className="frame grid gap-x-8 gap-y-16 lg:grid-cols-12">
                    {index % 2 === 0 ? [wideTile, tallTile] : [tallTile, wideTile]}
                  </div>
                  {bleed[index] && <BleedTile {...tile(bleed[index])} />}
                </div>
              );
            })}
            {bleed.slice(pairs.length).map((product) => (
              <BleedTile key={product.id} {...tile(product)} />
            ))}
            {others.length > 0 && (
              <div className="frame grid gap-x-8 gap-y-16 sm:grid-cols-2 lg:grid-cols-3">
                {others.map((product) => (
                  <TallTile key={product.id} {...tile(product)} />
                ))}
              </div>
            )}
          </div>
        )}
      </section>

      {headset && features && (
        <HeadsetFilm
          product={headset}
          features={features}
          inCart={quantityOf(headset.id)}
          onAdd={onAdd}
        />
      )}

      <section className="on-light py-20 md:py-32" aria-labelledby="custos-title">
        <div className="frame grid gap-y-10 lg:grid-cols-12 lg:gap-x-8 lg:gap-y-20">
          <h2 id="custos-title" className="title h-section max-w-[10ch] lg:col-span-5">
            Pilha maior, frete zero
          </h2>
          <div className="lg:col-span-7 lg:pt-3">
            <ShippingScale subtotal={subtotal} />
            <a href={cart.length ? hrefOf("cart") : "#produtos"} className="btn btn-line mt-9">
              {cart.length ? "Revisar o carrinho" : "Escolher peças"}
            </a>
          </div>
          <h3 className="mt-6 text-xl font-semibold leading-snug tracking-[-0.02em] lg:col-span-5 lg:mt-0">
            Três formas de pagar, todas simuladas
          </h3>
          <dl className="-mt-4 lg:col-span-7 lg:mt-0">
            {PAYMENTS.map(({ name, text }) => (
              <div
                key={name}
                className="grid gap-1 border-t border-[color:var(--rule)] py-5 sm:grid-cols-[9rem_1fr] sm:gap-6"
              >
                <dt className="text-lg font-semibold leading-snug">{name}</dt>
                <dd className="quiet max-w-[52ch]">{text}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>
    </>
  );
}
