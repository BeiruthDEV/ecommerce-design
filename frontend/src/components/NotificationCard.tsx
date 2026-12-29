import { formatDateTime, ptBR } from "../lib/format";
import type { Notification } from "../types";

const CHANNELS: Record<string, string> = { email: "E-mail simulado", dashboard: "Painel" };

export function NotificationCard({ notification }: { notification: Notification }) {
  // O canal já aparece no título da linha; repetir no texto só ocupa espaço.
  const text = ptBR(notification.message).replace(/^(Painel: |E-mail simulado para )/, "");
  return (
    <li className="border-t border-[color:var(--rule)] py-4 text-[0.9375rem] leading-snug">
      <div className="flex items-baseline justify-between gap-4">
        <strong className="font-semibold">{CHANNELS[notification.channel] ?? notification.channel}</strong>
        <span className="quiet num text-[0.875rem]">{formatDateTime(notification.created_at)}</span>
      </div>
      <p className="quiet mt-1 break-words">{upperFirst(text)}</p>
    </li>
  );
}

function upperFirst(text: string) {
  // Texto que começa por endereço de e-mail fica como está.
  return /^\S+@/.test(text) ? text : text.charAt(0).toUpperCase() + text.slice(1);
}
