import { expect, type Page, test } from "@playwright/test";

const TOKEN = "e2e-token";

async function openGames(page: Page) {
  await page.addInitScript((token) => {
    (window as unknown as { pywebview: unknown }).pywebview = {
      api: { get_token: async () => token },
    };
  }, TOKEN);
  await page.goto("/");
  await page.getByRole("button", { name: "الألعاب", exact: true }).click();
}

test.beforeEach(async ({ request }) => {
  const headers = { "X-LLMPerf-Token": TOKEN };
  await request.put("/api/settings", { headers, data: { lang: "ar", digits: "latn" } });
  await request.put("/api/games", { headers, data: { games: [], free_vram: false, boost: false } });
});

// الوضع الوهمي: التقاط فوري بإطارات مُصطنعة عبر نفس المساعد والمنفّذ الحقيقيين
test("add a game, capture twice and compare the sessions", async ({ page, request }) => {
  await request.post("/api/helper/enable", { headers: { "X-LLMPerf-Token": TOKEN }, data: {} });
  await openGames(page);
  await page.getByLabel("اسم ملف اللعبة، مثل cs2.exe").fill("cs2.exe");
  await page.getByRole("button", { name: "إضافة", exact: true }).click();
  await expect(page.getByText("cs2.exe").first()).toBeVisible();

  const start = page.getByRole("button", { name: "ابدأ القياس" });
  await expect(start).toBeEnabled();
  await start.click();
  await expect(page.locator(".page-games tbody tr")).toHaveCount(1);
  // اسم الملف بالثانية؛ ننتظر ثانية حتى لا يتطابق اسما الجلستين
  await page.waitForTimeout(1100);
  await start.click();
  await expect(page.locator(".page-games tbody tr")).toHaveCount(2);

  const boxes = page.locator('.page-games tbody input[type="checkbox"]');
  await boxes.nth(0).check();
  await boxes.nth(1).check();
  await expect(page.getByRole("list", { name: "مقارنة الجلستين" })).toContainText("%");
  // الرسم يظهر بمنحنيين على نفس المحور
  const chart = page.getByRole("img", { name: "منحنى زمن الإطار" });
  await expect(chart).toBeVisible();
  await expect(chart.locator("polyline")).toHaveCount(2);
});

test("free-VRAM switch is saved", async ({ page }) => {
  await openGames(page);
  const toggle = page.getByRole("switch", { name: "إخلاء الكرت أثناء اللعب" });
  await expect(toggle).toHaveAttribute("aria-checked", "false");
  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-checked", "true");
  await page.reload();
  await page.getByRole("button", { name: "الألعاب", exact: true }).click();
  await expect(page.getByRole("switch", { name: "إخلاء الكرت أثناء اللعب" })).toHaveAttribute("aria-checked", "true");
});

test("boost switch is saved", async ({ page }) => {
  await openGames(page);
  const toggle = page.getByRole("switch", { name: "تعزيز تلقائي أثناء اللعب" });
  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-checked", "true");
  await page.reload();
  await page.getByRole("button", { name: "الألعاب", exact: true }).click();
  await expect(page.getByRole("switch", { name: "تعزيز تلقائي أثناء اللعب" })).toHaveAttribute("aria-checked", "true");
});
