import type { Order, PaymentMethod, Product } from "../types";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

/** A API não respondeu (fora do ar, CORS, rede). Diferente de um erro que ela devolveu. */
export class ConnectionError extends Error {}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

type ValidationIssue = { loc?: (string | number)[]; msg?: string };

const FIELD_LABELS: Record<string, string> = {
  customer_name: "Nome",
  customer_email: "E-mail",
  address: "Endereço",
  payment_method: "Forma de pagamento",
  items: "Itens",
  status: "Status",
};

/** O FastAPI devolve `detail` como texto nos HTTPException e como lista nos erros 422 de validação. */
function readDetail(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const fields = (detail as ValidationIssue[])
      .map((issue) => FIELD_LABELS[String(issue.loc?.[1] ?? "")])
      .filter(Boolean);
    if (fields.length) return `Confira os campos: ${[...new Set(fields)].join(", ")}.`;
  }
  return "Erro inesperado na API.";
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...options?.headers,
      },
    });
  } catch {
    throw new ConnectionError(`Sem resposta da API em ${API_URL}.`);
  }

  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new ApiError(readDetail(error?.detail), response.status);
  }

  return response.json() as Promise<T>;
}

export type Purchase = {
  customer_name: string;
  customer_email: string;
  address: string;
  payment_method: PaymentMethod;
  items: { product_id: number; quantity: number }[];
  /** O total que a pessoa viu. Se o preço mudou, a API recusa em vez de cobrar outro valor. */
  expected_total: number;
};

export const api = {
  listProducts: () => request<Product[]>("/products"),
  /** Repetir com a mesma `key` devolve o mesmo pedido, sem cobrar de novo. */
  checkout: (purchase: Purchase, key: string) =>
    request<Order & { tracking_code: string }>("/checkout", {
      method: "POST",
      headers: { "Idempotency-Key": key },
      body: JSON.stringify(purchase),
    }),
  trackOrder: (code: string) =>
    request<Order>("/tracking", { headers: { "Tracking-Code": code } }),
};
