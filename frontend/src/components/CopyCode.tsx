import { Check, Copy } from "lucide-react";
import { useEffect, useRef, useState } from "react";

export function CopyCode({ code, label }: { code: string; label: string }) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  const timer = useRef(0);
  const text = useRef<HTMLElement>(null);
  useEffect(() => () => window.clearTimeout(timer.current), []);

  async function copy() {
    try {
      await navigator.clipboard.writeText(code);
      setState("copied");
    } catch {
      // Sem permissão de área de transferência: deixa o código selecionado para copiar à mão.
      if (text.current) window.getSelection()?.selectAllChildren(text.current);
      setState("failed");
    }
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setState("idle"), 2400);
  }

  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-3 rounded-[var(--radius)] border border-[color:var(--field)] py-2 pl-4 pr-2">
      <code ref={text} className="num min-w-0 flex-1 break-words py-2 font-[inherit] font-medium leading-snug">
        {code}
      </code>
      <button type="button" className="btn btn-line min-h-[44px]" onClick={copy} aria-label={`Copiar ${label}`}>
        {state === "copied" ? <Check size={16} aria-hidden="true" /> : <Copy size={16} aria-hidden="true" />}
        <span aria-live="polite">
          {state === "copied" ? "Copiado" : state === "failed" ? "Selecionado" : "Copiar"}
        </span>
      </button>
    </div>
  );
}
