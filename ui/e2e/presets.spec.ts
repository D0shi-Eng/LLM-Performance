import { expect, test } from "@playwright/test";

const TOKEN = "e2e-token";

// الوضع الوهمي: سجل في الذاكرة ومساعد داخل العملية
test("privacy preset applies every item and undoes in one click", async ({ page, request }) => {
  const headers = { "X-LLMPerf-Token": TOKEN };
  await request.put("/api/settings", { headers, data: { lang: "ar", digits: "latn" } });
  await request.post("/api/helper/enable", { headers, data: {} });
  await request.get("/api/helper", { headers });
  await page.addInitScript((token) => {
    (window as unknown as { pywebview: unknown }).pywebview = { api: { get_token: async () => token } };
  }, TOKEN);
  await page.goto("/");
  await page.getByRole("button", { name: "التحكم", exact: true }).click();

  const tile = page.getByRole("article", { name: "خصوصية" });
  await tile.getByRole("button", { name: "طبّق النمط" }).click();
  await expect(page.getByText(/طُبّق \d+ تغيير/)).toBeVisible();
  await expect(tile.getByRole("button", { name: "مطبّق بالكامل" })).toBeDisabled();
  await expect(page.getByRole("switch", { name: "Copilot في ويندوز" })).toHaveAttribute("aria-checked", "false");

  await tile.getByRole("button", { name: "تراجع عن النمط" }).click();
  await expect(tile.getByRole("button", { name: "طبّق النمط" })).toBeEnabled();
  await expect(page.getByRole("switch", { name: "Copilot في ويندوز" })).toHaveAttribute("aria-checked", "true");
});
