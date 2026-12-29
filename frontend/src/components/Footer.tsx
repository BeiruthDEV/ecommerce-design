import { hrefOf } from "../lib/route";

export function Footer() {
  return (
    <footer className="on-green">
      <div className="frame grid gap-10 pb-12 pt-16 md:grid-cols-12 md:gap-8 md:pt-24">
        <div className="md:col-span-5">
          <p className="title text-4xl md:text-5xl">Design Shop</p>
          <ul className="mt-6 flex flex-wrap gap-x-6 gap-y-1">
            <li>
              <a href="#produtos" className="link inline-flex min-h-[44px] items-center">
                Produtos
              </a>
            </li>
            <li>
              <a href={hrefOf("cart")} className="link inline-flex min-h-[44px] items-center">
                Carrinho
              </a>
            </li>
            <li>
              <a href={hrefOf("orders")} className="link inline-flex min-h-[44px] items-center">
                Pedidos
              </a>
            </li>
          </ul>
        </div>
        <div className="quiet grid gap-4 text-[0.9375rem] md:col-span-6 md:col-start-7 md:grid-cols-2 md:gap-8 md:self-end">
          <p>
            As imagens são ilustrações originais em 3D, feitas para este projeto. Não são fotos dos
            produtos.
          </p>
          <p>
            Projeto de demonstração. Os pagamentos são simulados: nada é cobrado e nada é enviado.
          </p>
        </div>
      </div>
    </footer>
  );
}
