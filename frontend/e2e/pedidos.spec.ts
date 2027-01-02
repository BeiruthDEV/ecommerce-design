import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

const API = "http://localhost:8000";
const ADMIN = { Authorization: `Bearer ${process.env.ADMIN_TOKEN ?? "admin-local"}` };

const estoque = async (request: APIRequestContext, produto: string): Promise<number> => {
  const produtos = await (await request.get(`${API}/products`)).json();
  return produtos.find((item: { name: string }) => item.name === produto).stock;
};

const mudarStatus = async (request: APIRequestContext, pedido: number, status: string) => {
  const resposta = await request.patch(`${API}/orders/${pedido}/status`, {
    headers: ADMIN,
    data: { status },
  });
  expect(resposta.status()).toBe(200);
};

// As compras são de verdade: sem repor, a suíte só passaria nas primeiras vezes.
test.beforeAll(async ({ request }) => {
  const produtos = await (await request.get(`${API}/products`)).json();
  for (const { id, stock } of produtos) {
    if (stock >= 50) continue;
    const resposta = await request.post(`${API}/products/${id}/counts`, {
      headers: ADMIN,
      data: { counted: 1000, reason: "estoque para os testes da loja" },
    });
    expect(resposta.status()).toBe(200);
  }
});

async function encherCarrinho(page: Page, produto: string) {
  if (page.url() === "about:blank") await page.goto("/");
  else await page.getByRole("link", { name: "Produtos" }).first().click();
  await page
    .locator("#produtos")
    .getByRole("button", { name: `Adicionar ${produto} ao carrinho` })
    .first()
    .click();
  await page.getByRole("link", { name: /^Carrinho/ }).first().click();
  await page.getByRole("button", { name: "Preencher com dados de demonstração" }).click();
}

const finalizar = (page: Page) =>
  page.getByLabel("Resumo do pedido").getByRole("button", { name: "Finalizar pedido" }).click();

/** Compra e devolve o número do pedido mostrado na confirmação. */
async function comprar(page: Page, produto = "Headset", pagamento = "Pix"): Promise<number> {
  await encherCarrinho(page, produto);
  await page.getByRole("radio", { name: new RegExp(pagamento) }).check({ force: true });
  await finalizar(page);
  return numeroDoPedido(page);
}

async function numeroDoPedido(page: Page): Promise<number> {
  const titulo = page.getByRole("heading", { level: 1, name: /^Pedido \d+/ });
  await expect(titulo).toBeVisible();
  return Number(/\d+/.exec(await titulo.innerText())![0]);
}

const cartao = (page: Page, pedido: number) =>
  page.getByRole("article", { name: `Pedido ${pedido}`, exact: true });

test("o pedido continua na tela depois de recarregar", async ({ page }) => {
  const recusadas: string[] = [];
  page.on("response", (resposta) => {
    if (resposta.url().startsWith(API) && !resposta.ok()) {
      recusadas.push(`${resposta.status()} ${resposta.url()}`);
    }
  });

  const pedido = await comprar(page);
  await expect(cartao(page, pedido)).toContainText("PIX-ECO-");
  await page.reload();

  await expect(cartao(page, pedido)).toContainText("PIX-ECO-");
  await expect(page.getByRole("alert")).toHaveCount(0);
  expect(recusadas).toEqual([]);
});

test("cada navegador vê só os próprios pedidos", async ({ page, browser }) => {
  const primeiro = await comprar(page);
  const segundo = await comprar(page, "Headset", "Boleto");
  await page.reload();
  await expect(page.getByRole("article")).toHaveCount(2);
  await expect(cartao(page, primeiro)).toBeVisible();
  await expect(cartao(page, segundo)).toBeVisible();

  const outra = await (await browser.newContext()).newPage();
  await outra.goto("http://localhost:5173/#/pedidos");

  await expect(outra.getByText("Nenhum pedido ainda")).toBeVisible();
  await expect(outra.getByRole("article")).toHaveCount(0);
});

test("o cliente vê o andamento, mas não o muda", async ({ page, request }) => {
  const pedido = await comprar(page, "Headset", "Cartão");
  await expect(page.getByRole("combobox")).toHaveCount(0);

  for (const [status, visto] of [
    ["Em separacao", "Em separação"],
    ["Enviado", "Enviado"],
    ["Entregue", "Entregue"],
  ]) {
    await mudarStatus(request, pedido, status);
    await page.reload();
    await expect(cartao(page, pedido).locator("[aria-current=step]")).toHaveText(visto);
  }
});

test("pedido cancelado mostra o estorno", async ({ page, request }) => {
  const pedido = await comprar(page, "Headset", "Cartão");
  await mudarStatus(request, pedido, "Cancelado");
  await page.reload();

  await expect(cartao(page, pedido)).toContainText("Cancelado");
  await expect(cartao(page, pedido)).toContainText(/Estorno.*R\$\s439,80/);
});

for (const [caso, falhar] of [
  ["a resposta se perde", "abort"],
  ["o servidor responde 503", "503"],
]) {
  test(`tentar de novo depois que ${caso} não cria outro pedido`, async ({ page, request }) => {
    const antes = await estoque(request, "Headset");
    await encherCarrinho(page, "Headset");
    // A API recebe e grava a compra; o cliente é que não fica sabendo.
    await page.route(`${API}/checkout`, async (rota) => {
      const resposta = await rota.fetch();
      expect(resposta.status()).toBe(201);
      if (falhar === "abort") await rota.abort();
      else await rota.fulfill({ response: resposta, status: 503, json: { detail: "Fora do ar" } });
    });
    await finalizar(page);
    await expect(page.getByRole("alert")).toContainText("não há risco de comprar duas vezes");
    await page.unroute(`${API}/checkout`);

    await finalizar(page);

    const pedido = await numeroDoPedido(page);
    expect(await estoque(request, "Headset")).toBe(antes - 1);
    await page.reload();
    await expect(cartao(page, pedido)).toBeVisible();
  });
}

test("duas compras iguais seguidas são dois pedidos", async ({ page }) => {
  expect(await comprar(page)).not.toBe(await comprar(page));
});

test("preço que mudou não é cobrado sem avisar", async ({ page, request }) => {
  const antes = await estoque(request, "Headset");
  await page.route(`${API}/products`, async (rota) => {
    const resposta = await rota.fetch();
    const produtos = await resposta.json();
    for (const produto of produtos) produto.price -= 100;
    await rota.fulfill({ response: resposta, json: produtos });
  });
  await encherCarrinho(page, "Headset");
  await page.unroute(`${API}/products`);

  await finalizar(page);

  await expect(page.getByRole("alert")).toContainText("O total mudou");
  expect(await estoque(request, "Headset")).toBe(antes);
  await expect(page.getByLabel("Resumo do pedido")).toContainText("439,80");
  await finalizar(page);
  await numeroDoPedido(page);
});

test("o total do carrinho é o cobrado, até no meio centavo do desconto", async ({ page }) => {
  // 5% de 6.899,90 são 344,995.
  await encherCarrinho(page, "Notebook Gamer");
  await expect(page.getByLabel("Resumo do pedido")).toContainText("6.554,90");

  await finalizar(page);

  const pedido = await numeroDoPedido(page);
  await expect(cartao(page, pedido)).toContainText("6.554,90");
});

test("API fora do ar não apaga os pedidos guardados", async ({ page }) => {
  const pedido = await comprar(page);
  await page.route(`${API}/tracking`, (rota) => rota.abort());
  await page.reload();
  await expect(page.getByText("Os pedidos não carregaram")).toBeVisible();
  await page.unroute(`${API}/tracking`);

  await page.getByRole("button", { name: "Tentar de novo" }).click();

  await expect(cartao(page, pedido)).toBeVisible();
});

test("voltar à aba mostra o que mudou", async ({ page, request }) => {
  const pedido = await comprar(page);
  await mudarStatus(request, pedido, "Cancelado");
  await page.getByRole("link", { name: "Produtos" }).first().click();

  await page.getByRole("link", { name: /^Pedidos/ }).first().click();

  await expect(cartao(page, pedido)).toContainText("Cancelado");
  await expect(cartao(page, pedido)).not.toContainText("PIX-ECO-");
});

test("consulta lenta não apaga o pedido recém-criado", async ({ page }) => {
  const primeiro = await comprar(page);
  // A resposta do primeiro só chega depois que o segundo já está na tela.
  let soltar = () => {};
  const espera = new Promise<void>((resolve) => (soltar = resolve));
  await page.route(`${API}/tracking`, async (rota) => {
    await espera;
    await rota.continue();
  }, { times: 1 });
  await page.reload();
  const segundo = await comprar(page);
  soltar();

  await expect(cartao(page, primeiro)).toBeVisible();
  await expect(cartao(page, segundo)).toBeVisible();
});

test("código que o banco não conhece não atrapalha os outros", async ({ page }) => {
  const pedido = await comprar(page);
  await page.evaluate(() => {
    const chave = "design-shop:pedidos";
    const codigos = JSON.parse(localStorage.getItem(chave)!);
    localStorage.setItem(chave, JSON.stringify([...codigos, crypto.randomUUID()]));
  });
  await page.reload();

  await expect(page.getByRole("article")).toHaveCount(1);
  await expect(cartao(page, pedido)).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("avisa quando só parte dos pedidos carrega", async ({ page }) => {
  await comprar(page);
  await comprar(page);
  await page.route(`${API}/tracking`, (rota) => rota.abort(), { times: 1 });
  await page.reload();
  await expect(page.getByRole("article")).toHaveCount(1);
  await expect(page.getByRole("alert")).toContainText("Nem todos os pedidos");

  await page.getByRole("button", { name: "Tentar de novo" }).click();

  await expect(page.getByRole("article")).toHaveCount(2);
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("dados estragados no navegador não derrubam a loja", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("design-shop:pedidos", "{isto não é json"));
  await page.goto("/#/pedidos");
  await expect(page.getByText("Nenhum pedido ainda")).toBeVisible();
});

test("o carrinho pede dados inventados antes de a pessoa digitar", async ({ page }) => {
  await page.goto("/");
  await page
    .locator("#produtos")
    .getByRole("button", { name: "Adicionar Headset ao carrinho" })
    .first()
    .click();
  await page.getByRole("link", { name: /^Carrinho/ }).first().click();

  await expect(page.getByRole("region", { name: "Entrega" })).toContainText(
    "Use dados inventados: o que você digitar fica gravado.",
  );
});
