import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import { useMemo, useState } from "react";

import { currency, ptBR } from "../lib/format";
import { FREE_SHIPPING_FROM, SHIPPING_FEE } from "../lib/pricing";
import { useMediaQuery } from "../lib/scroll";
import type { Product } from "../types";
import { AddButton } from "./AddButton";
import { stockText } from "./ProductTile";
import { Thumb } from "./Thumb";

type CompareTableProps = {
  products: Product[];
  quantityOf: (productId: number) => number;
  onAdd: (product: Product) => void;
};

type Order = "none" | "ascending" | "descending";

const shippingAlone = (product: Product) =>
  product.price >= FREE_SHIPPING_FROM ? "Grátis" : currency.format(SHIPPING_FEE);

export function CompareTable({ products, quantityOf, onAdd }: CompareTableProps) {
  const [order, setOrder] = useState<Order>("none");
  const roomy = useMediaQuery("(min-width: 900px)");
  const sorted = useMemo(() => {
    if (order === "none") return products;
    const factor = order === "ascending" ? 1 : -1;
    return [...products].sort((a, b) => (a.price - b.price) * factor);
  }, [products, order]);

  const cycle = () => setOrder((current) => (current === "ascending" ? "descending" : "ascending"));
  const Icon = order === "ascending" ? ArrowUp : order === "descending" ? ArrowDown : ArrowUpDown;
  const sortLabel = order === "ascending" ? "Ordenar do maior preço" : "Ordenar do menor preço";

  if (!roomy) {
    return (
      <div>
        <button type="button" onClick={cycle} className="btn btn-line mb-2" aria-label={sortLabel}>
          Preço
          <Icon size={16} aria-hidden="true" />
        </button>
        <ul>
          {sorted.map((product) => (
            <li key={product.id} className="border-t border-[color:var(--rule)] py-5">
              <div className="flex items-center gap-4">
                <Thumb product={product} className="h-[72px] w-24" />
                <div className="min-w-0 flex-1">
                  <h3 className="text-lg font-semibold leading-tight">{ptBR(product.name)}</h3>
                  <p className="num mt-1 text-lg font-medium leading-tight">
                    {currency.format(product.price)}
                  </p>
                </div>
                <AddButton
                  product={product}
                  inCart={quantityOf(product.id)}
                  onAdd={onAdd}
                  shape="round"
                />
              </div>
              <p className="quiet mt-3 text-[0.9375rem]">{ptBR(product.description)}</p>
              <p className="quiet mt-1 text-[0.9375rem]">
                {stockText(product)}. Frete comprando só esta peça: {shippingAlone(product).replace("Grátis", "grátis")}.
              </p>
            </li>
          ))}
        </ul>
      </div>
    );
  }

  return (
    <table className="w-full border-collapse text-left">
      <caption className="sr-only">Comparação das peças por estoque, frete e preço</caption>
      <thead className="quiet text-[0.9375rem]">
        <tr>
          <th scope="col" className="pb-3 font-medium">
            Peça
          </th>
          <th scope="col" className="pb-3 pr-6 font-medium">
            Estoque
          </th>
          <th scope="col" className="pb-3 pr-6 font-medium">
            Frete, só esta peça
          </th>
          <th scope="col" aria-sort={order} className="pb-3 pr-8 text-right font-medium">
            <button
              type="button"
              onClick={cycle}
              className="-mr-2 inline-flex min-h-[44px] items-center gap-1.5 rounded px-2 font-semibold text-[color:var(--ink)]"
              aria-label={`Preço. ${sortLabel}`}
            >
              Preço
              <Icon size={16} aria-hidden="true" />
            </button>
          </th>
          <th scope="col" className="pb-3">
            <span className="sr-only">Comprar</span>
          </th>
        </tr>
      </thead>
      <tbody>
        {sorted.map((product) => (
          <tr key={product.id} className="border-t border-[color:var(--rule)] align-middle">
            <th scope="row" className="py-4 pr-8 font-normal">
              <div className="flex items-center gap-5">
                <Thumb product={product} className="h-[72px] w-24" />
                <div>
                  <span className="block text-xl font-semibold leading-tight tracking-[-0.02em]">
                    {ptBR(product.name)}
                  </span>
                  <span className="quiet mt-1 block max-w-[52ch] text-[0.9375rem] leading-snug">
                    {ptBR(product.description)}
                  </span>
                </div>
              </div>
            </th>
            <td className="whitespace-nowrap py-4 pr-6">{stockText(product)}</td>
            <td className="num whitespace-nowrap py-4 pr-6">{shippingAlone(product)}</td>
            <td className="num whitespace-nowrap py-4 pr-8 text-right text-xl font-bold tracking-[-0.02em]">
              {currency.format(product.price)}
            </td>
            <td className="py-4 text-right">
              <AddButton product={product} inCart={quantityOf(product.id)} onAdd={onAdd} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
