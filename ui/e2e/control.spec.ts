import { expect, type Page, test } from "@playwright/test";

const TOKEN = "e2e-token";

async function openApp(page: Page) {
  await page.addInitScript((token) => {
    (window as unknown as { pywebview: unknown }).pywebview = {
      api: { get_token: async () => token },
    };
  }, TOKEN);
  await page.goto("/");
}

test.beforeEach(async ({ request }) => {
  const headers = { "X-LLMPerf-Token": TOKEN };
  await request.post("/api/servers/stop", { headers });
  await request.put("/api/settings", { headers, data: { lang: "ar", digits: "latn" } });
});

test("overview fills the screen without empty space below", async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1080 });
  await openApp(page);
  await expect(page.locator(".bottom-grid > .card")).toHaveCount(4);
  const content = await page.locator(".content").boundingBox();
  const bottom = await page.locator(".bottom-grid").boundingBox();
  const gap = content!.y + content!.height - (bottom!.y + bottom!.height);
  expect(gap).toBeLessThan(40);
});

test("start and stop a profile from the models page", async ({ page }) => {
  await openApp(page);
  await page.getByRole("button", { name: "النماذج" }).click();
  // صفحات أخرى قد تضيف ملفات (تنزيل المكتبة)؛ نستهدف الملف المزروع باسمه
  await expect(page.locator(".profile-item", { hasText: "bonsai2-27b" })).toBeVisible();
  await expect(page.locator(".command-preview")).toContainText("--cache-type-k q4_0");
  await page.locator(".model-main").getByRole("button", { name: "تشغيل" }).click();
  await expect(page.locator(".model-main .pill-ready")).toBeVisible({ timeout: 10_000 });
  await page.locator(".model-main").getByRole("button", { name: "إيقاف" }).click();
  await expect(page.locator(".model-main .pill-stopped")).toBeVisible({ timeout: 10_000 });
});

test("logs page shows the fake server output", async ({ page }) => {
  await openApp(page);
  await page.getByRole("button", { name: "النماذج" }).click();
  await page.locator(".model-main").getByRole("button", { name: "تشغيل" }).click();
  await expect(page.locator(".model-main .pill-ready")).toBeVisible({ timeout: 10_000 });
  await page.getByRole("button", { name: "السجلات" }).click();
  await expect(page.getByTestId("log-view")).toContainText("[fake] model loaded");
});

test("settings rejects stop above 85 before saving", async ({ page }) => {
  await openApp(page);
  await page.getByRole("button", { name: "الإعدادات" }).click();
  await page.getByLabel("إيقاف عند (°C)").fill("90");
  await expect(page.getByRole("button", { name: "حفظ" })).toBeDisabled();
});

test("visual snapshots of models page", async ({ page }) => {
  await openApp(page);
  await page.getByRole("button", { name: "النماذج" }).click();
  await expect(page.locator(".fit-card")).toBeVisible();
  await expect(page).toHaveScreenshot("models-rtl.png", { fullPage: true });
});

test("lab runs two benchmarks and compares them", async ({ page }) => {
  await openApp(page);
  await page.getByRole("button", { name: "المختبر" }).click();
  const panel = page.locator(".page-lab .card").first();
  await panel.getByLabel("الهدف").selectOption("external");
  await panel.getByLabel("التكرارات").fill("2");
  for (const label of ["base-a", "base-b"]) {
    await panel.getByLabel("وصف القياس").fill(label);
    await panel.getByRole("button", { name: "ابدأ القياس" }).click();
    await expect(panel.getByRole("status")).toContainText("اكتمل القياس", { timeout: 15_000 });
    await expect(page.getByRole("checkbox", { name: label })).toBeVisible();
  }
  await page.getByRole("checkbox", { name: "base-a" }).check();
  await page.getByRole("checkbox", { name: "base-b" }).check();
  await page.getByRole("button", { name: "قارن المحددين" }).click();
  await expect(page.locator("#compare-title")).toContainText("base-a");
  await expect(page.locator(".compare-metric")).toHaveCount(6);
});

test("auto-tuning measures candidates and keeps current when no real gain", async ({ page }) => {
  await openApp(page);
  await page.getByRole("button", { name: "المختبر" }).click();
  const panel = page.locator("section[aria-labelledby='tune-title']");
  await panel.getByLabel("عدد المرشحين").fill("3");
  await panel.getByRole("button", { name: "ابدأ الضبط" }).click();
  await expect(panel.getByText("لا يوجد تحسن حقيقي")).toBeVisible({ timeout: 20_000 });
  await expect(panel.locator(".pill-trial-measured")).toHaveCount(3);
  await panel.getByRole("button", { name: "طبّق كنسخة جديدة" }).first().click();
  await expect(panel.getByText("حُفظ كنسخة")).toBeVisible();
});

test("dropdown options stay readable in dark theme", async ({ page, request }) => {
  await request.put("/api/settings", { headers: { "X-LLMPerf-Token": TOKEN }, data: { theme: "dark" } });
  await openApp(page);
  await page.getByRole("button", { name: "المختبر" }).click();
  const colors = await page.locator("select").first().evaluate((select) => {
    const option = Array.from((select as HTMLSelectElement).options).find((item) => !item.selected)!;
    const style = getComputedStyle(option);
    return { background: style.backgroundColor, color: style.color };
  });
  await request.put("/api/settings", { headers: { "X-LLMPerf-Token": TOKEN }, data: { theme: "system" } });
  // خلفية داكنة صلبة ونص فاتح: لا نص فاتح على أبيض
  expect(colors.background).toBe("rgb(27, 31, 46)");
  expect(colors.color).toBe("rgb(236, 238, 245)");
});

test("logs page has a tool activity tab", async ({ page }) => {
  await openApp(page);
  await page.getByRole("button", { name: "السجلات" }).click();
  await page.getByRole("tab", { name: "نشاط الأداة" }).click();
  await expect(page.getByTestId("log-view")).toContainText("Port scan", { timeout: 10_000 });
});
