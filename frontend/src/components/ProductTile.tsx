import { useRef } from "react";

import { currency, ptBR } from "../lib/format";
import { kindOf, realPhoto, STAGES, type Kind } from "../lib/media";
import { mix, smooth, span, useReducedMotion, useScrollProgress } from "../lib/scroll";
import type { Product } from "../types";
import { AddButton } from "./AddButton";

type TileProps = {
  product: Product;
  inCart: number;
  onAdd: (product: Product) => void;
};

export function stockText(product: Product) {
  if (product.stock <= 0) return "Sem estoque";
  if (product.stock <= 3) return product.stock === 1 ? "Última unidade" : `Últimas ${product.stock} unidades`;
  return `${product.stock} em estoque`;
}

/** Preço, estoque e botão: mesma ordem e mesmo alinhamento em todas as peças, para comparar de relance. */
function Purchase({ product, inCart, onAdd }: TileProps) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-4 xl:gap-x-10">
      <div>
        <p className="num text-[1.625rem] font-bold leading-none tracking-[-0.025em]">
          {currency.format(product.price)}
        </p>
        <p className="quiet num mt-2 text-[0.9375rem] leading-tight">
          {stockText(product)}
          {inCart > 0 && (
            <>
              <span aria-hidden="true"> / </span>
              <span className="font-semibold text-[color:var(--ink)]">{inCart} no carrinho</span>
            </>
          )}
        </p>
      </div>
      <AddButton product={product} inCart={inCart} onAdd={onAdd} />
    </div>
  );
}

function Picture({
  product,
  kind,
  sizes,
  className = "",
}: {
  product: Product;
  kind: Kind | null;
  sizes: string;
  className?: string;
}) {
  const photo = realPhoto(product);
  if (photo) {
    return <img src={photo} alt={ptBR(product.name)} loading="lazy" decoding="async" className={className} />;
  }
  if (!kind) {
    return (
      <div className="grid h-full min-h-[240px] place-items-center p-8 text-center">
        <span className="quiet">Sem imagem cadastrada</span>
      </div>
    );
  }
  const { src, srcSet, width, height, alt } = STAGES[kind];
  return (
    <img
      src={src}
      srcSet={srcSet}
      sizes={sizes}
      width={width}
      height={height}
      alt={alt}
      loading="lazy"
      decoding="async"
      className={className}
    />
  );
}

export function WideTile({ product, inCart, onAdd }: TileProps) {
  const kind = kindOf(product.name);
  return (
    <article className="tile flex h-full flex-col">
      <div className="stage aspect-[3/2] lg:flex-1">
        <Picture
          product={product}
          kind={kind}
          sizes="(min-width: 1024px) 66vw, 100vw"
          className="stage-zoom lg:absolute lg:inset-0"
        />
      </div>
      <div className="grid gap-x-10 gap-y-4 pt-5 xl:grid-cols-[1fr_auto] xl:items-end">
        <div className="grid gap-3">
          <h3 className="title h-product">{ptBR(product.name)}</h3>
          <p className="quiet max-w-[44ch]">{ptBR(product.description)}</p>
        </div>
        <Purchase product={product} inCart={inCart} onAdd={onAdd} />
      </div>
    </article>
  );
}

export function TallTile({ product, inCart, onAdd }: TileProps) {
  const kind = kindOf(product.name);
  const tone = kind ? STAGES[kind].tone : "light";
  return (
    <article className="tile flex h-full flex-col">
      <div className="stage aspect-[4/5]" data-tone={tone}>
        <Picture
          product={product}
          kind={kind}
          sizes="(min-width: 1024px) 32vw, 100vw"
          className="stage-zoom"
        />
      </div>
      <div className="flex flex-1 flex-col gap-3 pt-5">
        <h3 className="title h-product">{ptBR(product.name)}</h3>
        <p className="quiet max-w-[40ch]">{ptBR(product.description)}</p>
        <div className="mt-auto pt-2">
          <Purchase product={product} inCart={inCart} onAdd={onAdd} />
        </div>
      </div>
    </article>
  );
}

/** Cena de borda a borda: a moldura se abre até a largura da tela enquanto sobe. */
export function BleedTile({ product, inCart, onAdd }: TileProps) {
  const kind = kindOf(product.name);
  const reduced = useReducedMotion();
  const stage = useRef<HTMLDivElement>(null);
  const zoom = useRef<HTMLDivElement>(null);

  useScrollProgress(
    stage,
    (progress) => {
      if (!stage.current || !zoom.current) return;
      const t = smooth(span(progress, 0.08, 0.46));
      const gutter = Math.min(64, Math.max(20, window.innerWidth * 0.044));
      stage.current.style.clipPath = t === 1 ? "none" : `inset(0 ${Math.round(mix(gutter, 0, t))}px round ${mix(6, 0, t).toFixed(1)}px)`;
      zoom.current.style.transform = `scale(${mix(1.14, 1, span(progress, 0, 0.8)).toFixed(4)})`;
    },
    { range: "view", enabled: !reduced },
  );

  return (
    <article className="tile">
      <div ref={stage} className="overflow-hidden bg-[color:var(--green-2)]">
        <div ref={zoom} className="aspect-[4/3] sm:aspect-[21/9] sm:max-h-[86svh] sm:w-full">
          <Picture
            product={product}
            kind={kind}
            sizes="(min-width: 600px) 100vw, 170vw"
            className="h-full w-full object-cover object-[72%_50%] sm:object-center"
          />
        </div>
      </div>
      <div className="frame grid gap-4 pt-6 lg:grid-cols-12 lg:items-end lg:gap-8">
        <div className="lg:col-span-4">
          <h3 className="title h-product">{ptBR(product.name)}</h3>
        </div>
        <p className="quiet max-w-[44ch] lg:col-span-4">{ptBR(product.description)}</p>
        <div className="mt-1 lg:col-span-4">
          <Purchase product={product} inCart={inCart} onAdd={onAdd} />
        </div>
      </div>
    </article>
  );
}
