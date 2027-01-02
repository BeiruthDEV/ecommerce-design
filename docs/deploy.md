# Demonstração online

API no Render, banco no Neon, os dois no plano gratuito. **Ainda não foi publicado:** o `render.yaml` foi escrito pela documentação do Render e nunca rodou lá.

## Passo a passo

1. **Neon:** crie um projeto e copie o endereço de conexão **direto**, com "Connection pooling" desligado. O endereço com pool recusa uma opção que a API usa.
2. **Render:** *New → Blueprint* e escolha este repositório. Ele lê o `render.yaml` e pede três valores:

| Variável | Valor |
|---|---|
| `DATABASE_URL` | O endereço do Neon |
| `FRONTEND_ORIGINS` | O endereço da loja, como `https://design-shop.onrender.com` |
| `VITE_API_URL` | O endereço da API, como `https://design-shop-api.onrender.com` |

3. Os endereços finais aparecem depois da criação, e o Render pode acrescentar um sufixo ao nome. Se forem diferentes do que você preencheu, corrija as variáveis e republique os dois serviços (a loja precisa ser compilada de novo).

Confira o preço e os limites antes, porque mudam.

## O que esta demonstração não é

- **A primeira visita demora.** O servidor gratuito dorme sem tráfego e leva cerca de um minuto para acordar. Manter acordado com um robô gastaria a cota mensal do banco, porque o worker consulta o banco a cada segundo.
- **Não é a arquitetura do `compose.yaml`.** API, worker e gateway dividem um servidor (`python -m demo.start`).
- **O gateway esquece tudo ao reiniciar.** O estorno de um pedido pago antes do reinício fica tentando para sempre. Só o administrador estorna, então o visitante não percebe.
- **Pix e boleto não são pagos.** Ficam pendentes até a reserva expirar.
- **O estoque se repõe sozinho**, como ajuste no livro, quando um produto fica com menos de 5 unidades.
- **Qualquer pessoa pode comprar, sem limite por visitante.** Nome, e-mail e endereço digitados ficam no banco. O carrinho pede dados inventados, mas nada impede dados reais: apague o banco de vez em quando.

Para abrir as rotas administrativas em `/docs`, use o `ADMIN_TOKEN` que o Render gerou. Não o publique.
