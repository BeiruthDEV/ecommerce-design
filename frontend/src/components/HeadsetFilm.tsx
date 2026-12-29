import { useEffect, useMemo, useRef } from "react";

import { currency, ptBR } from "../lib/format";
import { clamp01, mix, smooth, span, useMediaQuery, useReducedMotion, useScrollProgress } from "../lib/scroll";
import type { Product } from "../types";
import { AddButton } from "./AddButton";
import { stockText } from "./ProductTile";

const files = import.meta.glob<string>("../assets/film/*.webp", {
  eager: true,
  query: "?url",
  import: "default",
});
/** O nome do arquivo é a posição no percurso, de 00000 a 10000: há mais quadros onde a câmera anda mais. */
const shots = Object.keys(files)
  .map((path) => ({
    small: path.includes("/sm-"),
    at: Number(/(\d{5})\.webp$/.exec(path)?.[1]) / 10000,
    src: files[path],
  }))
  .sort((a, b) => a.at - b.at);
const FULL = shots.filter((shot) => !shot.small);
const SMALL = shots.filter((shot) => shot.small);

function nearest(list: typeof shots, u: number) {
  let best = 0;
  for (let index = 1; index < list.length; index += 1) {
    if (Math.abs(list[index].at - u) < Math.abs(list[best].at - u)) best = index;
  }
  return best;
}

/** Em pé: centro horizontal do quadro em cada parada, ampliação e fração da altura livre para a imagem. */
const PORTRAIT = [
  { x: 0.48, scale: 1, room: 0.68 },
  { x: 0.54, scale: 1, room: 0.68 },
  { x: 0.63, scale: 1.12, room: 0.68 },
  { x: 0.5, scale: 0.8, room: 0.6 },
];
/** Os arquivos sm- trazem só esta fração da largura do quadro, já centrada no foco (design/render/export.py). */
const CROP = 0.62;

function framing(u: number) {
  const stop = Math.min(2, Math.floor(u * 3));
  const t = smooth(u * 3 - stop);
  return {
    x: mix(PORTRAIT[stop].x, PORTRAIT[stop + 1].x, t),
    scale: mix(PORTRAIT[stop].scale, PORTRAIT[stop + 1].scale, t),
    room: mix(PORTRAIT[stop].room, PORTRAIT[stop + 1].room, t),
  };
}

/** Mesmo valor de --green: é a cor em que os quadros foram compostos. */
const GREEN = "#10251e";

type Features = [string, string, string];

/** Só o que a própria descrição do produto diz, e só se der para casar cada item com a cena que o mostra. */
export function readFeatures(description: string): Features | null {
  const list = /\bcom (.+?)\.?$/i.exec(description)?.[1]?.split(/,\s*|\s+e\s+/) ?? [];
  const microphone = list.find((item) => /microfone/i.test(item));
  const pads = list.find((item) => /almofada/i.test(item));
  const rest = list.find((item) => item !== microphone && item !== pads);
  if (!microphone || !pads || !rest) return null;
  const tidy = (item: string) => {
    const text = ptBR(item.trim());
    return text[0].toUpperCase() + text.slice(1);
  };
  return [tidy(rest), tidy(microphone), tidy(pads)];
}

type HeadsetFilmProps = {
  product: Product;
  features: Features;
  inCart: number;
  onAdd: (product: Product) => void;
};

export function HeadsetFilm({ product, features, inCart, onAdd }: HeadsetFilmProps) {
  const reduced = useReducedMotion();
  const portrait = useMediaQuery("(max-width: 767px), (max-aspect-ratio: 1/1)");
  const phone = useMediaQuery("(max-width: 599px) and (max-aspect-ratio: 1/1)");
  const sources = phone ? SMALL : FULL;
  const track = useRef<HTMLElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const captions = useRef<(HTMLDivElement | null)[]>([]);
  const frames = useRef<(HTMLImageElement | undefined)[]>([]);
  const progress = useRef(0);
  const name = ptBR(product.name);

  const draw = useMemo(
    () => () => {
      const surface = canvas.current;
      const context = surface?.getContext("2d");
      if (!surface || !context) return;
      const width = surface.clientWidth;
      const height = surface.clientHeight;
      const density = Math.min(window.devicePixelRatio || 1, portrait ? 2 : 1.5);
      if (surface.width !== Math.round(width * density) || surface.height !== Math.round(height * density)) {
        surface.width = Math.round(width * density);
        surface.height = Math.round(height * density);
      }
      const u = progress.current;
      const last = sources.length - 1;
      const base = nearest(sources, u);

      let drawWidth = Math.max(width, height * 1.6);
      let focus = 0.5;
      let room = 1;
      if (portrait) {
        const view = framing(u);
        drawWidth = Math.max(width * 1.3, height * 0.6 * 1.6) * view.scale;
        focus = view.x;
        room = view.room;
      }
      const drawHeight = drawWidth / 1.6;
      const top = portrait ? Math.max(56, 56 + (height * room - drawHeight) / 2) : (height - drawHeight) / 2;

      const usable = (index: number) => {
        const image = frames.current[index];
        return image?.complete && image.naturalWidth > 0 ? { image, at: sources[index].at } : null;
      };
      // Enquanto os quadros chegam, usa o mais próximo já carregado.
      let current = usable(base);
      for (let distance = 1; !current && distance <= last; distance += 1) {
        current = usable(base - distance) ?? usable(base + distance);
      }
      context.setTransform(density, 0, 0, density, 0, 0);
      context.fillStyle = GREEN;
      context.fillRect(0, 0, width, height);
      if (!current) return;
      const from = phone ? framing(current.at).x - CROP / 2 : 0;
      const share = phone ? CROP : 1;
      context.drawImage(current.image, width / 2 + (from - focus) * drawWidth, top, share * drawWidth, drawHeight);
      if (portrait) {
        // Em pé o quadro não cobre a tela: as bordas se dissolvem no fundo em vez de acabar em corte.
        const dissolve = (edge: number, depth: number) => {
          const fade = context.createLinearGradient(0, edge, 0, edge + depth);
          fade.addColorStop(0, GREEN);
          fade.addColorStop(1, "#10251e00");
          context.fillStyle = fade;
          context.fillRect(0, Math.min(edge, edge + depth), width, Math.abs(depth));
        };
        dissolve(top - 1, drawHeight * 0.26);
        dissolve(top + drawHeight + 1, drawHeight * -0.12);
      }
    },
    [sources, portrait, phone],
  );

  // Os quadros só descem quando a cena está a uma tela e meia de distância.
  useEffect(() => {
    const section = track.current;
    if (!section || reduced) return;
    frames.current = [];
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (!entry.isIntersecting) return;
        observer.disconnect();
        // Primeiro um quadro a cada quatro, depois o resto: dá para rolar antes de tudo chegar.
        const order = [...sources.keys()].sort((a, b) => (a % 4 ? 1 : 0) - (b % 4 ? 1 : 0) || a - b);
        for (const index of order) {
          const image = new Image();
          image.decoding = "async";
          image.onload = draw;
          image.src = sources[index].src;
          frames.current[index] = image;
        }
      },
      { rootMargin: "150% 0px" },
    );
    observer.observe(section);
    const resize = new ResizeObserver(draw);
    if (canvas.current) resize.observe(canvas.current);
    return () => {
      observer.disconnect();
      resize.disconnect();
    };
  }, [sources, draw, reduced]);

  useScrollProgress(
    track,
    (value) => {
      const u = clamp01(span(value, 0.04, 0.92));
      progress.current = u;
      draw();
      captions.current.forEach((caption, index) => {
        if (!caption) return;
        const center = index / 3;
        const enter = index === 0 ? 1 : span(u, center - 0.165, center - 0.08);
        const leave = index === 3 ? 0 : span(u, center + 0.085, center + 0.155);
        const shown = smooth(enter) * (1 - smooth(leave));
        caption.style.opacity = shown.toFixed(3);
        caption.style.visibility = shown > 0.01 ? "visible" : "hidden";
        caption.style.transform = `translate3d(0, ${((1 - smooth(enter)) * 28 - smooth(leave) * 28).toFixed(1)}px, 0)`;
      });
    },
    { enabled: !reduced, ease: 0.2 },
  );

  const buy = (
    <>
      <p className="num text-2xl font-bold tracking-[-0.025em]">{currency.format(product.price)}</p>
      <p className="quiet num mb-5 mt-1.5 text-[0.9375rem]">{stockText(product)}</p>
      <AddButton product={product} inCart={inCart} onAdd={onAdd} />
    </>
  );

  if (reduced) {
    return (
      <section className="on-green py-20" aria-labelledby="film-title">
        <div className="frame grid gap-10 lg:grid-cols-3">
          <h2 id="film-title" className="title h-section lg:col-span-3">
            {name} de perto
          </h2>
          {features.map((feature, index) => (
            <figure key={feature}>
              <img
                src={FULL[nearest(FULL, index / 3)].src}
                alt=""
                loading="lazy"
                width={1280}
                height={800}
                className="h-auto w-full"
              />
              <figcaption className="title mt-4 text-2xl">{feature}</figcaption>
            </figure>
          ))}
          <div className="lg:col-span-3">{buy}</div>
        </div>
      </section>
    );
  }

  return (
    <section ref={track} className="film-track on-green" aria-labelledby="film-title">
      <div className="film-pin">
        <canvas ref={canvas} className="absolute inset-0 h-full w-full" aria-hidden="true" />
        <h2 id="film-title" className="sr-only">
          {name} de perto
        </h2>
        {features.map((feature, index) => (
          <div
            key={feature}
            ref={(node) => {
              captions.current[index] = node;
            }}
            className="film-caption"
            data-stop={index}
          >
            <p className="title text-[clamp(2.5rem,6.2vw,6rem)]">{feature}</p>
          </div>
        ))}
        <div
          ref={(node) => {
            captions.current[3] = node;
          }}
          className="film-caption"
          data-stop={3}
        >
          <p className="title mb-3 text-[clamp(2.25rem,4vw,4rem)]">{name}</p>
          {buy}
        </div>
      </div>
    </section>
  );
}
