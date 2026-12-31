/**
 * Códigos que abrem os pedidos feitos neste navegador, do mais novo para o mais antigo.
 * Não há cadastro: quem perde o código perde o acesso ao pedido.
 */
const KEY = "design-shop:pedidos";

/** Cobre o navegador que bloqueia o armazenamento: os pedidos duram até a página fechar. */
let memory: string[] = [];

export function savedCodes(): string[] {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(KEY) ?? "[]");
    if (!Array.isArray(saved)) return memory;
    const codes = saved.filter((code): code is string => typeof code === "string");
    return [...new Set([...memory, ...codes])];
  } catch {
    return memory;
  }
}

export function saveCode(code: string) {
  // Lê de novo antes de gravar: outra aba pode ter comprado nesse meio-tempo.
  const codes = [...new Set([code, ...savedCodes()])];
  memory = codes;
  try {
    localStorage.setItem(KEY, JSON.stringify(codes));
  } catch {
    // Fica só na memória.
  }
}
