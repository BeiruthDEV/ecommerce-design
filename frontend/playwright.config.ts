import { defineConfig } from "@playwright/test";

/** Exige a API no ar (docker compose up). A loja é a versão compilada, como em produção. */
export default defineConfig({
  testDir: "./e2e",
  // Os testes dividem o mesmo banco e conferem o estoque: um de cada vez.
  workers: 1,
  forbidOnly: true,
  timeout: 20_000,
  expect: { timeout: 5_000 },
  use: { baseURL: "http://localhost:5173", locale: "pt-BR", timezoneId: "America/Sao_Paulo" },
  webServer: {
    command: "npm run build && npm run preview -- --port 5173 --strictPort",
    url: "http://localhost:5173",
    reuseExistingServer: false,
  },
});
