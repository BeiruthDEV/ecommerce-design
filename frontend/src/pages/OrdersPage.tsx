import { useState } from "react";

import { EmptyState } from "../components/EmptyState";
import { NotificationCard } from "../components/NotificationCard";
import { OrderCard } from "../components/OrderCard";
import { OrderResult } from "../components/OrderResult";
import { plural } from "../lib/format";
import type { Notification, Order } from "../types";

type OrdersPageProps = {
  orders: Order[];
  notifications: Notification[];
  latest: Order | null;
  loading: boolean;
  error: string | null;
  busy: boolean;
  onRetry: () => void;
  onStatusChange: (orderId: number, status: string) => void;
  onRebuild: (order: Order) => void;
};

const SHOWN = 6;

export function OrdersPage({
  orders,
  notifications,
  latest,
  loading,
  error,
  busy,
  onRetry,
  onStatusChange,
  onRebuild,
}: OrdersPageProps) {
  const [allNotifications, setAllNotifications] = useState(false);
  const [allOrders, setAllOrders] = useState(false);
  const visible = allNotifications ? notifications : notifications.slice(0, SHOWN);

  return (
    <>
      <section className="on-green pb-14 pt-32 md:pb-20 md:pt-44">
        <div className="frame">
          {latest ? (
            <OrderResult order={latest} onRebuild={onRebuild} />
          ) : (
            <>
              <h1 className="title h-section">Pedidos</h1>
              <p className="quiet mt-5 max-w-[52ch] text-lg">
                Mude o status de um pedido e o Observer do backend registra dois avisos: um e-mail
                simulado e uma entrada no painel.
              </p>
            </>
          )}
        </div>
      </section>

      <section className="on-light pb-24 pt-14 md:pb-32 md:pt-20">
        <div className="frame grid gap-x-8 gap-y-16 lg:grid-cols-12">
          <div className="lg:col-span-8">
            <div className="flex items-baseline justify-between gap-6 pb-6">
              <h2 className="title text-[clamp(1.75rem,2.8vw,2.5rem)]">Histórico</h2>
              {orders.length > 0 && (
                <p className="quiet num">{plural(orders.length, "pedido", "pedidos")}</p>
              )}
            </div>
            {loading && orders.length === 0 ? (
              <div role="status">
                <span className="sr-only">Carregando pedidos</span>
                {[0, 1].map((index) => (
                  <div key={index} className="grid gap-8 py-8 md:grid-cols-[176px_1fr]" aria-hidden="true">
                    <div className="skeleton h-32" />
                    <div>
                      <div className="skeleton h-8 w-1/3" />
                      <div className="skeleton mt-6 h-4 w-full" />
                      <div className="skeleton mt-3 h-4 w-2/3" />
                    </div>
                  </div>
                ))}
              </div>
            ) : error && orders.length === 0 ? (
              <div role="alert">
                <EmptyState
                  title="Os pedidos não carregaram"
                  description={error}
                  action={
                    <button type="button" className="btn btn-buy" onClick={onRetry}>
                      Tentar de novo
                    </button>
                  }
                />
              </div>
            ) : orders.length === 0 ? (
              <EmptyState
                title="Nenhum pedido ainda"
                description="Finalize uma compra para acompanhar o pedido e as mudanças de status aqui."
                action={
                  <a href="#produtos" className="btn btn-buy">
                    Escolher peças
                  </a>
                }
              />
            ) : (
              <>
                {(allOrders ? orders : orders.slice(0, SHOWN)).map((order) => (
                  <OrderCard key={order.id} order={order} busy={busy} onStatusChange={onStatusChange} />
                ))}
                {orders.length > SHOWN && (
                  <button
                    type="button"
                    className="btn btn-line"
                    aria-expanded={allOrders}
                    onClick={() => setAllOrders((value) => !value)}
                  >
                    {allOrders ? "Mostrar só os recentes" : `Ver todos os ${orders.length} pedidos`}
                  </button>
                )}
              </>
            )}
          </div>

          <aside className="lg:col-span-4 lg:pl-8" aria-labelledby="avisos-title">
            <div className="lg:sticky lg:top-24">
              <h2 id="avisos-title" className="title pb-6 text-[clamp(1.75rem,2.8vw,2.5rem)]">
                Avisos do Observer
              </h2>
              {notifications.length === 0 ? (
                <p className="quiet border-t border-[color:var(--rule)] pt-4">
                  Os avisos simulados aparecem quando um pedido muda de status.
                </p>
              ) : (
                <>
                  <ul>
                    {visible.map((notification) => (
                      <NotificationCard key={notification.id} notification={notification} />
                    ))}
                  </ul>
                  {notifications.length > SHOWN && (
                    <button
                      type="button"
                      className="btn btn-line mt-4"
                      aria-expanded={allNotifications}
                      onClick={() => setAllNotifications((value) => !value)}
                    >
                      {allNotifications ? "Mostrar menos" : `Ver todos os ${notifications.length} avisos`}
                    </button>
                  )}
                </>
              )}
            </div>
          </aside>
        </div>
      </section>
    </>
  );
}
