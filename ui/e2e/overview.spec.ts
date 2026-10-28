import { expect, type Page, test } from "@playwright/test";

const TOKEN = "e2e-token";

// نحاكي جسر pywebview الذي يسلّم رمز الجلسة داخل النافذة الحقيقية
async function openApp(page: Page) {
  await page.addInitScript((token) => {
    (window as unknown as { pywebview: unknown }).pywebview = {
      api: { get_token: async () => token },
    };
  }, TOKEN);
  await page.goto("/");
}

// مثل النافذة الحقيقية: الجسر يصل بعد تحميل الصفحة ثم يُطلق حدث pywebviewready
async function openAppWithLateBridge(page: Page) {
  await page.addInitScript((token) => {
    setTimeout(() => {
      (window as unknown as { pywebview: unknown }).pywebview = {
        api: { get_token: async () => token },
      };
      window.dispatchEvent(new Event("pywebviewready"));
    }, 500);
  }, TOKEN);
  await page.goto("/");
}

test.beforeEach(async ({ request }) => {
  await request.put("/api/settings", {
    headers: { "X-LLMPerf-Token": TOKEN },
    data: { lang: "ar", digits: "latn" },
  });
});

test("arabic rtl by default", async ({ page }) => {
  await openApp(page);
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.locator("html")).toHaveAttribute("lang", "ar");
  await expect(page.locator('[data-testid^="kpi-"]')).toHaveCount(6);
  await expect(page.getByRole("status")).toBeVisible({ timeout: 3_000 });
  await expect(page.locator(".connection-open")).toBeVisible();
});

test("switch to english persists", async ({ page }) => {
  await openApp(page);
  await page.getByRole("button", { name: "English" }).click();
  await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
  await page.waitForTimeout(300);
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
  await expect(page.getByRole("heading", { name: "LLM Performance Studio" })).toBeVisible();
});

const dynamicParts = (page: Page) => [
  page.locator(".chart-canvas"),
  page.locator(".kpi-value"),
  page.locator(".kpi-detail"),
  page.getByRole("status"),
];

test("visual snapshots in both directions", async ({ page }) => {
  await openApp(page);
  await expect(page.locator('[data-testid^="kpi-"]')).toHaveCount(6);
  await expect(page.getByRole("status")).toBeVisible();
  await expect(page).toHaveScreenshot("overview-rtl.png", { mask: dynamicParts(page), fullPage: true });
  await page.getByRole("button", { name: "English" }).click();
  await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
  await expect(page.getByRole("status")).toBeVisible();
  await expect(page).toHaveScreenshot("overview-ltr.png", { mask: dynamicParts(page), fullPage: true });
});

test("connects when the bridge is injected after load", async ({ page }) => {
  await openAppWithLateBridge(page);
  await expect(page.locator(".connection-open")).toBeVisible({ timeout: 5_000 });
  await expect(page.locator('[data-testid^="kpi-"]')).toHaveCount(6);
});

test("wide screens use the full width and taller charts", async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1080 });
  await openApp(page);
  await expect(page.locator('[data-testid^="kpi-"]')).toHaveCount(6);
  const content = await page.locator(".content").boundingBox();
  const nav = await page.locator(".nav-rail").boundingBox();
  const chart = await page.locator(".chart-canvas canvas").first().boundingBox();
  // المحتوى يأخذ كل العرض عدا شريط التنقل الجانبي
  expect(content!.width + nav!.width).toBeGreaterThan(1900);
  expect(chart!.height).toBeGreaterThan(320);
});

test("glass design in dark theme", async ({ page, request }) => {
  await request.put("/api/settings", {
    headers: { "X-LLMPerf-Token": TOKEN },
    data: { theme: "dark", lang: "en" },
  });
  await page.setViewportSize({ width: 1600, height: 1000 });
  await openApp(page);
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await expect(page.locator(".server-item")).toHaveCount(3);
  await page.screenshot({ path: "test-results/look-dark-en.png" });
  await request.put("/api/settings", {
    headers: { "X-LLMPerf-Token": TOKEN },
    data: { theme: "light", lang: "ar" },
  });
  await page.reload();
  await expect(page.locator(".server-item")).toHaveCount(3);
  await page.screenshot({ path: "test-results/look-light-ar.png" });
  await request.put("/api/settings", {
    headers: { "X-LLMPerf-Token": TOKEN },
    data: { theme: "system" },
  });
});
