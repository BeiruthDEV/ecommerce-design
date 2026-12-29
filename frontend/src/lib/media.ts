import type { Product } from "../types";

import headsetLayer from "../assets/stack/headset.webp";
import monitorContact from "../assets/stack/monitor-contact.webp";
import monitorLayer from "../assets/stack/monitor.webp";
import notebookContact from "../assets/stack/notebook-contact.webp";
import notebookLayer from "../assets/stack/notebook.webp";
import smartphoneContact from "../assets/stack/smartphone-contact.webp";
import smartphoneLayer from "../assets/stack/smartphone.webp";
import tecladoContact from "../assets/stack/teclado-contact.webp";
import tecladoLayer from "../assets/stack/teclado.webp";
import headsetStage from "../assets/stage/headset.webp";
import headsetStageSmall from "../assets/stage/headset-sm.webp";
import monitorStage from "../assets/stage/monitor.webp";
import monitorStageSmall from "../assets/stage/monitor-sm.webp";
import notebookStage from "../assets/stage/notebook.webp";
import notebookStageSmall from "../assets/stage/notebook-sm.webp";
import smartphoneStage from "../assets/stage/smartphone.webp";
import smartphoneStageSmall from "../assets/stage/smartphone-sm.webp";
import tecladoStage from "../assets/stage/teclado.webp";
import tecladoStageSmall from "../assets/stage/teclado-sm.webp";

export type Kind = "monitor" | "notebook" | "teclado" | "smartphone" | "headset";

/** Ordem da pilha, de baixo para cima. */
export const STACK_ORDER: Kind[] = ["monitor", "notebook", "teclado", "smartphone", "headset"];

type Layer = {
  src: string;
  /** Mesma peça iluminada com as de cima no lugar: traz a sombra de contato real. */
  contact?: string;
  /** Quadro da imagem em cm do modelo. */
  width: number;
  height: number;
  /** Altura do centro do quadro acima da base da peça, em cm. */
  center: number;
  /** Quanto a peça sobe a próxima, em cm. */
  rise: number;
  /** Área com desenho dentro do quadro, em cm: esquerda, topo, direita, base. */
  box: [number, number, number, number];
};

export const LAYERS: Record<Kind, Layer> = {
  monitor: { src: monitorLayer, contact: monitorContact, width: 76, height: 54, center: 9, rise: 19, box: [2.6, 3, 73.4, 41.9] },
  notebook: { src: notebookLayer, contact: notebookContact, width: 46, height: 28, center: 1, rise: 2.4, box: [1.5, 2.9, 44.5, 25.1] },
  teclado: { src: tecladoLayer, contact: tecladoContact, width: 46, height: 28, center: 1, rise: 3, box: [3.9, 6.9, 42.1, 20.9] },
  smartphone: { src: smartphoneLayer, contact: smartphoneContact, width: 20, height: 14, center: 0.5, rise: 1.3, box: [1.8, 3, 18.2, 11.1] },
  headset: { src: headsetLayer, width: 30, height: 30, center: 8.4, rise: 20, box: [4, 4.6, 26, 28.6] },
};

/** cos da elevação da câmera isométrica: converte altura do modelo em altura na imagem. */
export const ISO_UP = 0.8578;

/** Empilha as peças pedidas e devolve a posição de cada quadro em cm (y para baixo) e os limites do conjunto. */
export function buildPile(kinds: Kind[]) {
  const present = STACK_ORDER.filter((kind) => kinds.includes(kind));
  let z = 0;
  const pieces = present.map((kind, index) => {
    const layer = LAYERS[kind];
    const y = -(z + layer.center) * ISO_UP;
    z += layer.rise;
    const above = present[index + 1];
    const touching = above !== undefined && STACK_ORDER.indexOf(above) === STACK_ORDER.indexOf(kind) + 1;
    return { kind, y, touching };
  });
  const tops = pieces.map(({ kind, y }) => y - LAYERS[kind].height / 2 + LAYERS[kind].box[1]);
  const bottoms = pieces.map(({ kind, y }) => y - LAYERS[kind].height / 2 + LAYERS[kind].box[3]);
  const halves = pieces.map(({ kind }) => {
    const { width, box } = LAYERS[kind];
    return Math.max(width / 2 - box[0], box[2] - width / 2);
  });
  return {
    pieces,
    top: Math.min(0, ...tops),
    bottom: bottoms.length ? Math.max(...bottoms) : 0,
    half: Math.max(1, ...halves),
  };
}

type Stage = {
  src: string;
  srcSet: string;
  width: number;
  height: number;
  tone: "dark" | "light";
  shape: "wide" | "tall" | "bleed";
  alt: string;
};

const stage = (
  src: string,
  small: string,
  width: number,
  height: number,
  rest: Pick<Stage, "tone" | "shape" | "alt">,
): Stage => ({ src, srcSet: `${small} ${width / 2}w, ${src} ${width}w`, width, height, ...rest });

export const STAGES: Record<Kind, Stage> = {
  notebook: stage(notebookStage, notebookStageSmall, 1800, 1200, {
    tone: "dark",
    shape: "wide",
    alt: "Ilustração de um notebook aberto sobre uma superfície escura, com o teclado retroiluminado.",
  }),
  smartphone: stage(smartphoneStage, smartphoneStageSmall, 1200, 1500, {
    tone: "light",
    shape: "tall",
    alt: "Ilustração de um smartphone visto de frente e de costas, com três câmeras traseiras.",
  }),
  teclado: stage(tecladoStage, tecladoStageSmall, 2200, 944, {
    tone: "dark",
    shape: "bleed",
    alt: "Ilustração de um teclado mecânico ABNT2 visto de perto, com a tecla Ç, o Enter em destaque e o cabo ao fundo.",
  }),
  headset: stage(headsetStage, headsetStageSmall, 1200, 1500, {
    tone: "light",
    shape: "tall",
    alt: "Ilustração de um headset com arco metálico, almofadas escuras e microfone articulado.",
  }),
  monitor: stage(monitorStage, monitorStageSmall, 1800, 1200, {
    tone: "dark",
    shape: "wide",
    alt: "Ilustração de um monitor de moldura fina apoiado em um suporte com coluna de ajuste.",
  }),
};

const KIND_PATTERNS: [Kind, RegExp][] = [
  ["notebook", /notebook|laptop/i],
  ["smartphone", /smartphone|celular/i],
  ["headset", /headset|fone/i],
  ["teclado", /teclado/i],
  ["monitor", /monitor/i],
];

export function kindOf(name: string): Kind | null {
  return KIND_PATTERNS.find(([, pattern]) => pattern.test(name))?.[0] ?? null;
}

const STOCK_HOSTS = /(^|\.)(unsplash|pexels|shutterstock|istockphoto|gettyimages|pixabay)\.com$/i;

/** Foto real cadastrada no backend. Links de banco de imagens não contam como foto do produto. */
export function realPhoto(product: Product): string | null {
  if (!product.image_url) return null;
  try {
    return STOCK_HOSTS.test(new URL(product.image_url, window.location.href).hostname)
      ? null
      : product.image_url;
  } catch {
    return null;
  }
}
