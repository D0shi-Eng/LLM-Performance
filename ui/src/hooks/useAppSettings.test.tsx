import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { LangSwitch } from "../components/LangSwitch";
import ar from "../i18n/ar.json";
import { initI18n } from "../i18n";
import { applyLanguage } from "../lib/language";
import { Settings } from "../pages/Settings";
import { AppSettingsProvider } from "./useAppSettings";

const stored = { lang: "ar", digits: "latn", theme: "system", warn_temp_c: 75, stop_temp_c: 80, allow_without_sensor: false };

function mockBackend() {
  const puts: Record<string, unknown>[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      if (init?.method === "PUT") {
        const body = JSON.parse(init.body as string);
        puts.push(body);
        Object.assign(stored, body);
      }
      return new Response(JSON.stringify(url === "/api/settings" ? stored : {}));
    }),
  );
  return puts;
}

beforeEach(async () => {
  Object.assign(stored, { lang: "ar", theme: "system" });
  await initI18n("ar");
  applyLanguage("ar");
  window.pywebview = { api: { get_token: async () => "t" } };
});

test("top bar and settings page show the same language", async () => {
  mockBackend();
  render(
    <AppSettingsProvider>
      <LangSwitch />
      <Settings />
    </AppSettingsProvider>,
  );
  const select = await screen.findByRole("combobox", { name: ar.settings.language });
  await userEvent.click(screen.getByRole("button", { name: "English" }));
  await waitFor(() => expect(document.documentElement.lang).toBe("en"));
  expect(select).toHaveValue("en");
});

test("changing language in settings applies immediately without save", async () => {
  const puts = mockBackend();
  render(
    <AppSettingsProvider>
      <LangSwitch />
      <Settings />
    </AppSettingsProvider>,
  );
  await userEvent.selectOptions(await screen.findByRole("combobox", { name: ar.settings.language }), "en");
  await waitFor(() => expect(document.documentElement.dir).toBe("ltr"));
  expect(screen.getByRole("button", { name: "English" })).toHaveAttribute("aria-pressed", "true");
  expect(puts).toContainEqual({ lang: "en" });
});

test("saving thresholds never sends a stale language", async () => {
  const puts = mockBackend();
  render(
    <AppSettingsProvider>
      <LangSwitch />
      <Settings />
    </AppSettingsProvider>,
  );
  await screen.findByRole("combobox", { name: ar.settings.language });
  await userEvent.click(screen.getByRole("button", { name: "English" }));
  await userEvent.click(screen.getByRole("button", { name: /save|حفظ/i }));
  const saved = puts.at(-1)!;
  expect(saved).not.toHaveProperty("lang");
  expect(saved).toMatchObject({ warn_temp_c: 75, stop_temp_c: 80 });
});
