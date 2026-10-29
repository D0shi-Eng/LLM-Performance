import { expect, type Page, test } from "@playwright/test";

const TOKEN = "e2e-token";

async function openControlCenter(page: Page) {
  await page.addInitScript((token) => {
    (window as unknown as { pywebview: unknown }).pywebview = {
      api: { get_token: async () => token },
    };
  }, TOKEN);
  await page.goto("/");
  await page.getByRole("button", { name: "التحكم", exact: true }).click();
}

test.beforeEach(async ({ request }) => {
  await request.put("/api/settings", {
    headers: { "X-LLMPerf-Token": TOKEN },
    data: { lang: "ar", digits: "latn" },
  });
});

// الوضع الوهمي: سجل في الذاكرة ومساعد داخل العملية، فلا يُلمس الجهاز الحقيقي
test("deep control unlocks admin settings and every change can be undone", async ({ page }) => {
  await openControlCenter(page);
  const hags = page.getByRole("switch", { name: "جدولة GPU بالعتاد (HAGS)" });
  await expect(hags).toBeDisabled();

  await page.getByRole("button", { name: "تفعيل التحكم العميق" }).click();
  await page.getByRole("button", { name: "تحقق من الحالة" }).click();
  await expect(hags).toBeEnabled();

  await hags.click();
  await expect(page.getByText("طُبّق التغيير وتحققنا منه")).toBeVisible();
  await expect(hags).toHaveAttribute("aria-checked", "true");

  const steam = page.getByRole("switch", { name: "Steam" });
  await expect(steam).toHaveAttribute("aria-checked", "false");
  await steam.click();
  await expect(steam).toHaveAttribute("aria-checked", "true");

  await page.getByRole("button", { name: "تراجع عن الكل" }).click();
  await expect(hags).toHaveAttribute("aria-checked", "false");
  await expect(steam).toHaveAttribute("aria-checked", "false");
  await expect(page.getByText("تم التراجع").first()).toBeVisible();
});

test("control center fits a phone-width window without horizontal scroll", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await openControlCenter(page);
  await expect(page.getByRole("heading", { name: "سجل التغييرات" })).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);
});
