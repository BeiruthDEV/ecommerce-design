import { ArrowDown } from "lucide-react";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";

import { currency, ptBR } from "../lib/format";
import { buildPile, kindOf, LAYERS, STACK_ORDER, type Kind } from "../lib/media";
import { glide } from "../lib/route";
import { mix, smooth, span, useReducedMotion, useScrollProgress } from "../lib/scroll";
import type { Product } from "../types";
import { AddButton } from "./AddButton";

type HeroProps = {
  products: Product[];
  quantityOf: (productId: number) => number;
  onAdd: (product: Product) => void;
};

type Pose = { x: number; y: number; scale: number };
type Label = { left: number; top: number; line: [number, number] | null };

/** Destino de cada peça na vista explodida. `at` é o centro do desenho em fração da altura livre abaixo da navegação. */
const OPEN: Record<
  Kind,
  {
    at: number;
    zoom: number;
    side: "left" | "right";
    mobileWidth: number;
    /** Altura e ponto de partida do fio (cm a partir do eixo) quando não saem do meio da peça. */
    label?: { at: number; reach: number };
  }
> = {
  headset: { at: 0.145, zoom: 1, side: "right", mobileWidth: 0.34 },
  smartphone: { at: 0.338, zoom: 1.3, side: "left", mobileWidth: 0.34 },
  teclado: { at: 0.46, zoom: 1, side: "right", mobileWidth: 0.5 },
  notebook: { at: 0.603, zoom: 1, side: "left", mobileWidth: 0.5 },
  monitor: { at: 0.78, zoom: 1, side: "right", mobileWidth: 0.6, label: { at: 0.884, reach: 14 } },
};

const NAV_SPACE = 84;
const WORDS = ["Monte o", "seu", "setup."] as const;

function plan(width: number, height: number, kinds: Kind[]) {
  const pile = buildPile(kinds);
  const wide = width >= 900 && width / height >= 1.05;
  const pileHeight = pile.bottom - pile.top;

  const room = height - NAV_SPACE - 152;
  const unit = wide
    ? Math.min(width * 0.0108, height * 0.0172, 24)
    : Math.min(width * 0.0195, (room * 0.6) / pileHeight);
  const floor = wide ? height * 0.95 : height - 152;
  const middle = width / 2;
  const free = height - NAV_SPACE;

  const poses = new Map<Kind, { closed: Pose; open: Pose; label: Label }>();
  const gutter = Math.min(64, Math.max(20, width * 0.044));
  const openUnit = Math.min(free * 0.0111, width * 0.0078);
  const row = (free - 8) / kinds.length;

  for (const { kind, y } of pile.pieces) {
    const { width: frameWidth, height: frameHeight, box } = LAYERS[kind];
    const { at, zoom, side, mobileWidth, label } = OPEN[kind];
    const drawnWidth = box[2] - box[0];
    const drawnHeight = box[3] - box[1];
    const closed = { x: middle, y: floor + (y - pile.bottom) * unit, scale: 1 };

    // O desenho não ocupa o centro do quadro: compensa para alinhar pelo que se vê.
    const offsetX = frameWidth / 2 - (box[0] + box[2]) / 2;
    const offsetY = frameHeight / 2 - (box[1] + box[3]) / 2;

    if (wide) {
      const perCm = openUnit * zoom;
      const centerY = NAV_SPACE + free * at;
      const edge = (label?.reach ?? drawnWidth / 2) * perCm;
      const labelWidth = Math.min(340, width * 0.25);
      const labelLeft = side === "left" ? gutter : width - gutter - labelWidth;
      poses.set(kind, {
        closed,
        open: {
          x: middle + offsetX * perCm,
          y: centerY + offsetY * perCm,
          scale: perCm / unit,
        },
        label: {
          left: labelLeft,
          top: label ? NAV_SPACE + free * label.at : centerY,
          line:
            side === "left"
              ? [labelLeft + labelWidth, middle - edge - 18]
              : [middle + edge + 18, labelLeft - 24],
        },
      });
    } else {
      const index = kinds.length - 1 - pile.pieces.findIndex((piece) => piece.kind === kind);
      const centerY = NAV_SPACE + row * (index + 0.5);
      const perCm = Math.min((width * mobileWidth) / drawnWidth, (row * 1.12) / drawnHeight);
      const onLeft = index % 2 === 0;
      const centerX = width * (onLeft ? 0.27 : 0.73);
      poses.set(kind, {
        closed,
        open: {
          x: centerX + offsetX * perCm,
          y: centerY + offsetY * perCm,
          scale: perCm / unit,
        },
        label: { left: onLeft ? width * 0.56 : gutter, top: centerY, line: null },
      });
    }
  }

  // Título: no desktop as palavras se encaixam em volta e por dentro do arco do headset.
  const archY = floor + (-34.4 - pile.bottom) * unit;
  const titleSize = wide ? unit * 7.4 : Math.min(width * 0.245, (room * 0.385) / 2.64);
  const pileTop = floor - pileHeight * unit;

  return { wide, unit, middle, poses, titleSize, archY, pileTop, gutter };
}

export function Hero({ products, quantityOf, onAdd }: HeroProps) {
  const reduced = useReducedMotion();
  const track = useRef<HTMLElement>(null);
  const pin = useRef<HTMLDivElement>(null);
  const words = useRef<(HTMLSpanElement | null)[]>([]);
  const footer = useRef<HTMLDivElement>(null);
  const pieces = useRef(new Map<Kind, HTMLDivElement>());
  const contacts = useRef(new Map<Kind, HTMLImageElement>());
  const labels = useRef(new Map<Kind, HTMLDivElement>());
  const lines = useRef(new Map<Kind, HTMLDivElement>());
  const progress = useRef(0);
  const settle = useRef(reduced ? 1 : 0);
  const geometry = useRef<ReturnType<typeof plan> | null>(null);
  const [wide, setWide] = useState(() => window.innerWidth >= 900);

  const byKind = useMemo(() => {
    const map = new Map<Kind, Product>();
    for (const product of products) {
      const kind = kindOf(product.name);
      if (kind && !map.has(kind)) map.set(kind, product);
    }
    return map;
  }, [products]);
  // Sem resposta da API a pilha aparece inteira; com resposta, só o que está à venda.
  const kinds = useMemo(
    () => (products.length ? STACK_ORDER.filter((kind) => byKind.has(kind)) : STACK_ORDER),
    [products.length, byKind],
  );
  const cheapest = products.length ? Math.min(...products.map((product) => product.price)) : null;

  function draw() {
    const g = geometry.current;
    if (!g) return;
    const p = progress.current;

    kinds.forEach((kind, index) => {
      const element = pieces.current.get(kind);
      const pose = g.poses.get(kind);
      if (!element || !pose) return;
      const fromTop = kinds.length - 1 - index;
      const start = 0.03 + fromTop * 0.028;
      const t = smooth(span(p, start, start + 0.42));
      // Entrada: as peças chegam pouco afastadas e assentam umas sobre as outras.
      const arrive = 1 - Math.pow(1 - span(settle.current, index * 0.09, 0.62 + index * 0.09), 4);
      const lift = (1 - arrive) * (2 + index * 3.4) * g.unit;
      const x = mix(pose.closed.x, pose.open.x, t);
      const y = mix(pose.closed.y, pose.open.y, t) - lift;
      const scale = mix(1, pose.open.scale, t);
      element.style.transform = `translate3d(${x.toFixed(2)}px, ${y.toFixed(2)}px, 0) translate(-50%, -50%) scale(${scale.toFixed(4)})`;
      const contact = contacts.current.get(kind);
      if (contact) contact.style.opacity = String(Math.min(1 - span(t, 0, 0.16), smooth(span(arrive, 0.7, 1))));

      const shown = span(p, 0.5 + fromTop * 0.035, 0.6 + fromTop * 0.035);
      const label = labels.current.get(kind);
      if (label) {
        const eased = smooth(shown);
        label.style.visibility = shown > 0.02 ? "visible" : "hidden";
        label.style.opacity = eased.toFixed(3);
        label.style.transform = `translate3d(0, ${((1 - eased) * 14).toFixed(1)}px, 0) translateY(-50%)`;
      }
      const line = lines.current.get(kind);
      if (line) line.style.transform = `scaleX(${smooth(shown).toFixed(3)})`;
    });

    const part = smooth(span(p, 0.01, 0.26));
    const fade = 1 - span(p, 0.06, 0.24);
    const shift = part * g.unit * (g.wide ? 16 : 7);
    const directions = g.wide
      ? [[-1, 0], [0, -0.8], [1, 0]]
      : [[-1, 0], [-1.5, 0], [-2, 0]];
    words.current.forEach((word, index) => {
      if (!word) return;
      const [dx, dy] = directions[index];
      const { x, y, anchor } = word.dataset as Record<string, string>;
      word.style.transform = `translate3d(${(Number(x) + dx * shift).toFixed(2)}px, ${(Number(y) + dy * shift).toFixed(2)}px, 0) translate(${anchor}, -50%)`;
      word.style.opacity = fade.toFixed(3);
    });
    if (footer.current) {
      const visible = 1 - span(p, 0.02, 0.14);
      footer.current.style.opacity = visible.toFixed(3);
      footer.current.style.visibility = visible > 0 ? "visible" : "hidden";
    }
  }

  useLayoutEffect(() => {
    const container = pin.current;
    if (!container) return;

    const measure = () => {
      const g = plan(container.clientWidth, container.clientHeight, kinds);
      geometry.current = g;
      setWide(g.wide);
      for (const kind of kinds) {
        const element = pieces.current.get(kind);
        if (element) {
          element.style.width = `${LAYERS[kind].width * g.unit}px`;
          element.style.height = `${LAYERS[kind].height * g.unit}px`;
        }
        const pose = g.poses.get(kind);
        const label = labels.current.get(kind);
        if (label && pose) {
          label.style.left = `${pose.label.left}px`;
          label.style.top = `${pose.label.top}px`;
        }
        const line = lines.current.get(kind);
        if (line && pose) {
          const [from, to] = pose.label.line ?? [0, 0];
          line.style.left = `${from}px`;
          line.style.width = `${Math.max(0, to - from)}px`;
          line.style.top = `${pose.label.top}px`;
        }
      }
      const place = g.wide
        ? [
            { x: g.middle - 9.4 * g.unit, y: g.archY, anchor: "-100%" },
            { x: g.middle + 0.5 * g.unit, y: g.archY, anchor: "-50%" },
            { x: g.middle + 10.2 * g.unit, y: g.archY, anchor: "0%" },
          ]
        : [2.2, 1.32, 0.44].map((rows) => ({
            x: g.gutter - g.titleSize * 0.06,
            y: g.pileTop + 1.6 * g.unit - rows * g.titleSize,
            anchor: "0%",
          }));
      words.current.forEach((word, index) => {
        if (!word) return;
        word.style.fontSize = `${g.titleSize}px`;
        word.dataset.x = String(place[index].x);
        word.dataset.y = String(place[index].y);
        word.dataset.anchor = place[index].anchor;
      });
      draw();
    };

    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(container);
    return () => observer.disconnect();
    // draw lê refs; só a lista de peças muda a geometria.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [kinds, reduced, wide]);

  useEffect(() => {
    if (reduced) {
      settle.current = 1;
      draw();
      return;
    }
    let frame = 0;
    const began = performance.now();
    const tick = (now: number) => {
      settle.current = Math.min(1, (now - began) / 1100);
      draw();
      if (settle.current < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
    // Só na montagem: a entrada acontece uma vez.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useScrollProgress(
    track,
    (value) => {
      progress.current = value;
      draw();
    },
    { enabled: !reduced },
  );

  return (
    <section ref={track} className="hero-track on-green" data-scrub={!reduced} aria-labelledby="hero-title">
      <div ref={pin} className="hero-pin">
        <h1 id="hero-title">
          {WORDS.map((word, index) => (
            <span
              key={word}
              ref={(node) => {
                words.current[index] = node;
              }}
              className="hero-word"
              style={{ zIndex: 5 }}
            >
              {word}{" "}
            </span>
          ))}
        </h1>

        {kinds.map((kind, index) => {
          const layer = LAYERS[kind];
          return (
            <div
              key={kind}
              ref={(node) => {
                if (node) pieces.current.set(kind, node);
                else pieces.current.delete(kind);
              }}
              className="hero-piece"
              style={{ zIndex: kind === "headset" ? 6 : index }}
              aria-hidden="true"
            >
              <img src={layer.src} alt="" fetchPriority="high" />
              {layer.contact && (
                <img
                  ref={(node) => {
                    if (node) contacts.current.set(kind, node);
                    else contacts.current.delete(kind);
                  }}
                  src={layer.contact}
                  alt=""
                />
              )}
            </div>
          );
        })}

        {!reduced &&
          kinds.map((kind) => {
            const product = byKind.get(kind);
            if (!product) return null;
            const { side } = OPEN[kind];
            return (
              <div key={kind}>
                {wide && (
                  <div
                    ref={(node) => {
                      if (node) lines.current.set(kind, node);
                      else lines.current.delete(kind);
                    }}
                    className="hero-line"
                    style={{ transformOrigin: side === "left" ? "right" : "left" }}
                    aria-hidden="true"
                  />
                )}
                <div
                  ref={(node) => {
                    if (node) labels.current.set(kind, node);
                    else labels.current.delete(kind);
                  }}
                  className="hero-label z-10"
                  style={{ width: wide ? "min(340px, 25vw)" : "40vw" }}
                >
                  <p className="title text-[clamp(1.375rem,2.3vw,2.5rem)]">{ptBR(product.name)}</p>
                  <div className="mt-2 flex items-center gap-3 lg:mt-3 lg:gap-4">
                    <AddButton
                      product={product}
                      inCart={quantityOf(product.id)}
                      onAdd={onAdd}
                      shape="round"
                    />
                    <span className="num text-[0.9375rem] font-medium lg:text-lg">
                      {currency.format(product.price)}
                    </span>
                  </div>
                </div>
              </div>
            );
          })}

        <div
          ref={footer}
          className="frame absolute inset-x-0 bottom-0 z-10 flex flex-col gap-4 pb-5 md:flex-row md:items-end md:justify-between md:pb-9"
        >
          <p className="max-w-[17.5rem] text-[1.0625rem] leading-snug text-[color:var(--ink)] md:max-w-[19rem] md:text-lg md:leading-snug">
            Escolha as peças, revise a pilha e finalize em uma página só.
          </p>
          <div className="flex items-center gap-5 md:flex-col md:items-end md:gap-3">
            {cheapest !== null && (
              <span className="quiet num order-2 text-[0.9375rem] leading-tight md:order-none">
                Peças a partir de {currency.format(cheapest)}
              </span>
            )}
            <a href="#produtos" onClick={glide} className="btn btn-buy">
              Ver produtos
              <ArrowDown size={18} strokeWidth={2.4} aria-hidden="true" />
            </a>
          </div>
        </div>
      </div>
    </section>
  );
}
