import { kindOf, realPhoto } from "../lib/media";
import type { Product } from "../types";
import { Pile } from "./Pile";

/** Miniatura sobre bege, para as peças escuras não sumirem; enquadrada pelo desenho e não pelo quadro do arquivo. */
export function Thumb({ product, className = "" }: { product: Product; className?: string }) {
  const photo = realPhoto(product);
  const kind = kindOf(product.name);
  return (
    <div className={`on-light shrink-0 overflow-hidden rounded-[var(--radius)] !bg-[color:var(--beige-3)] ${className}`}>
      {photo ? (
        <img src={photo} alt="" loading="lazy" className="h-full w-full object-cover" />
      ) : (
        <div className="grid h-full place-items-center p-2">
          {kind && <Pile kinds={[kind]} width={32} height={24} maxScale={4} className="w-full" />}
        </div>
      )}
    </div>
  );
}
