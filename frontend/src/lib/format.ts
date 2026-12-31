export const currency = new Intl.NumberFormat("pt-BR", {
  style: "currency",
  currency: "BRL",
});

export const wholeCurrency = new Intl.NumberFormat("pt-BR", {
  style: "currency",
  currency: "BRL",
  maximumFractionDigits: 0,
});

const dateTimeFormat = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short",
  timeStyle: "short",
});

/** O backend grava com datetime.utcnow() e envia sem fuso; sem o "Z" o navegador leria como hora local. */
export function formatDateTime(value: string) {
  const hasZone = /(?:Z|[+-]\d{2}:?\d{2})$/.test(value);
  return dateTimeFormat.format(new Date(hasZone ? value : `${value}Z`));
}

/** Textos do backend vêm sem acento. A correção é só de exibição: nada volta para a API. */
const ACCENTS: Record<string, string> = {
  camera: "câmera",
  cartao: "cartão",
  codigo: "código",
  confortaveis: "confortáveis",
  digitavel: "digitável",
  esta: "está",
  iluminacao: "iluminação",
  invalida: "inválida",
  mecanico: "mecânico",
  nao: "não",
  separacao: "separação",
  removivel: "removível",
  tateis: "táteis",
};

function accent(word: string) {
  const fixed = ACCENTS[word.toLowerCase()];
  if (!fixed) return word;
  return word[0] === word[0].toUpperCase() ? fixed[0].toUpperCase() + fixed.slice(1) : fixed;
}

export function ptBR(text: string) {
  // Endereços de e-mail ficam como vieram.
  return text.replace(/\S+/g, (chunk) =>
    chunk.includes("@") ? chunk : chunk.replace(/[A-Za-z]+/g, accent),
  );
}

export function plural(count: number, one: string, many: string) {
  return `${count} ${count === 1 ? one : many}`;
}
