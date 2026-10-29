import { expect, type Page, test } from "@playwright/test";

const TOKEN = "e2e-token";

async function open(page: Page, nav: string) {
  await page.addInitScript((token) => {
    (window as unknown as { pywebview: unknown }).pywebview = { api: { get_token: async () => token } };
  }, TOKEN);
  await page.goto("/");
  await page.getByRole("button", { name: nav, exact: true }).click();
}

test.beforeEach(async ({ request }) => {
  await request.put("/api/settings", { headers: { "X-LLMPerf-Token": TOKEN }, data: { lang: "ar", digits: "latn" } });
});

// الوضع الوهمي: بث كلمات بتوقيت llama.cpp
test("chat streams a reply and shows generation speed", async ({ page }) => {
  await open(page, "المحادثة");
  const box = page.getByLabel(/اكتب رسالتك/);
  await box.fill("مرحبا");
  await box.press("Enter");
  await expect(page.locator(".chat-assistant p")).toContainText("رد تجريبي");
  await expect(page.getByRole("status")).toContainText("44.6");
  await expect(page.getByRole("button", { name: "إرسال" })).toBeVisible();
});

test("library search, fit estimate and download with ready profile", async ({ page }) => {
  await open(page, "المكتبة");
  await page.getByLabel("اسم النموذج، مثل qwen أو gemma").fill("qwen");
  await page.getByRole("button", { name: "بحث", exact: true }).click();
  await page.getByRole("button", { name: "الملفات" }).first().click();
  await expect(page.getByText("يلائم كرتك")).toBeVisible();
  await expect(page.getByText("أكبر من جهازك")).toBeVisible();
  await expect(page.getByText("mmproj-F16.gguf")).toHaveCount(0);
  await page.getByRole("button", { name: "تنزيل" }).first().click();
  await expect(page.getByText("اكتمل وتحققنا منه")).toBeVisible();
  await expect(page.getByText(/أُنشئ ملف الإعدادات/)).toBeVisible();
});
