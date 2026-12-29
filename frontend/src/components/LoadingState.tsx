/** Mesma grade da vitrine, para nada pular quando os produtos chegam. */
export function LoadingState() {
  return (
    <div role="status">
      <span className="sr-only">Carregando produtos</span>
      <div className="frame grid gap-x-8 gap-y-14 lg:grid-cols-12" aria-hidden="true">
        <div className="skeleton aspect-[3/2] lg:col-span-8 lg:aspect-auto" />
        <div className="lg:col-span-4">
          <div className="skeleton aspect-[4/5]" />
          <div className="skeleton mt-5 h-9 w-2/3" />
          <div className="skeleton mt-4 h-4 w-full" />
          <div className="skeleton mt-2 h-4 w-3/5" />
          <div className="skeleton mt-6 h-12 w-full !rounded-full" />
        </div>
      </div>
    </div>
  );
}
