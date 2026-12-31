import { useEffect, useRef, useState, type RefObject } from "react";

export function useMediaQuery(query: string) {
  const [matches, setMatches] = useState(() => window.matchMedia(query).matches);
  useEffect(() => {
    const media = window.matchMedia(query);
    const update = () => setMatches(media.matches);
    update();
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, [query]);
  return matches;
}

export const useReducedMotion = () => useMediaQuery("(prefers-reduced-motion: reduce)");

export const clamp01 = (value: number) => Math.min(1, Math.max(0, value));
/** Progresso local de um trecho [from, to] dentro de um progresso maior. */
export const span = (value: number, from: number, to: number) => clamp01((value - from) / (to - from));
export const smooth = (t: number) => t * t * (3 - 2 * t);
export const mix = (a: number, b: number, t: number) => a + (b - a) * t;

type Options = {
  /** "pin": 0 quando o topo encosta no topo da janela, 1 quando o fim encosta no fim.
   *  "view": 0 ao entrar por baixo, 1 ao sair por cima. */
  range?: "pin" | "view";
  /** Fração percorrida por quadro até o alvo. 1 = sem amortecimento. */
  ease?: number;
  enabled?: boolean;
};

/**
 * Liga um elemento à rolagem nativa sem sequestrá-la: lê a posição, amortece e entrega o progresso.
 * O laço só roda enquanto há diferença a percorrer e para fora da tela.
 */
export function useScrollProgress(
  ref: RefObject<HTMLElement | null>,
  onProgress: (progress: number) => void,
  { range = "pin", ease = 0.16, enabled = true }: Options = {},
) {
  const callback = useRef(onProgress);
  callback.current = onProgress;

  useEffect(() => {
    const element = ref.current;
    if (!element || !enabled) return;

    let frame = 0;
    let current = -1;
    let last = 0;
    let visible = true;

    const target = () => {
      const rect = element.getBoundingClientRect();
      const height = window.innerHeight;
      return range === "pin"
        ? clamp01(-rect.top / Math.max(1, rect.height - height))
        : clamp01((height - rect.top) / (height + rect.height));
    };

    const tick = (now: number) => {
      frame = 0;
      const goal = target();
      // Suavização por tempo: mesma duração em 30, 60 ou 120 quadros por segundo.
      const frames = last ? Math.min(6, (now - last) / 16.7) : 1;
      const next = current < 0 ? goal : current + (goal - current) * (1 - (1 - ease) ** frames);
      const settled = Math.abs(goal - next) < 0.0004;
      current = settled ? goal : next;
      last = settled ? 0 : now;
      callback.current(current);
      if (!settled) request();
    };
    const request = () => {
      if (!frame && visible) frame = requestAnimationFrame(tick);
    };

    const observer = new IntersectionObserver(
      ([entry]) => {
        visible = entry.isIntersecting;
        request();
      },
      { rootMargin: "20% 0px" },
    );
    observer.observe(element);
    window.addEventListener("scroll", request, { passive: true });
    window.addEventListener("resize", request);
    request();

    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      window.removeEventListener("scroll", request);
      window.removeEventListener("resize", request);
    };
  }, [ref, range, ease, enabled]);
}
