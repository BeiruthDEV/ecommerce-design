import { LoaderCircle, X } from "lucide-react";
import { useEffect, useState } from "react";

import { hrefOf } from "../lib/route";
import type { Notice as NoticeType } from "../types";
import { Thumb } from "./Thumb";

type NoticeProps = {
  notice: NoticeType | null;
  onDismiss: () => void;
};

const LIFETIME = 4200;

export function Notice({ notice, onDismiss }: NoticeProps) {
  // Guarda o último aviso para ele não sumir vazio enquanto a saída acontece.
  const [shown, setShown] = useState<NoticeType | null>(null);
  useEffect(() => {
    if (notice) setShown(notice);
  }, [notice]);

  useEffect(() => {
    // Erro fica até a pessoa fechar; "processando" fica até a resposta chegar.
    if (!notice || notice.type === "error" || notice.type === "busy") return;
    const timer = window.setTimeout(onDismiss, LIFETIME);
    return () => window.clearTimeout(timer);
  }, [notice, onDismiss]);

  return (
    <div
      className="notice"
      data-open={notice !== null}
      data-type={shown?.type}
      role={shown?.type === "error" ? "alert" : "status"}
    >
      {shown?.type === "busy" && (
        <LoaderCircle size={18} className="spin shrink-0" aria-hidden="true" />
      )}
      {shown?.product && <Thumb product={shown.product} className="-ml-3 h-11 w-14 rounded-[14px]" />}
      <p className="flex-1 py-2">{shown?.text}</p>
      {shown?.product && (
        <a href={hrefOf("cart")} onClick={onDismiss} className="btn btn-line min-h-[44px] px-4 text-[0.9375rem]">
          Ver carrinho
        </a>
      )}
      {shown && shown.type !== "busy" && !shown.product && (
        <button
          type="button"
          onClick={onDismiss}
          className="grid h-11 w-11 shrink-0 place-items-center rounded-full"
          aria-label="Fechar aviso"
        >
          <X size={18} aria-hidden="true" />
        </button>
      )}
    </div>
  );
}
