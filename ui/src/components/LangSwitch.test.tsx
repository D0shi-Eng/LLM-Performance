import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { AppSettingsProvider } from "../hooks/useAppSettings";
import { initI18n } from "../i18n";
import { applyLanguage } from "../lib/language";
import { LangSwitch } from "./LangSwitch";

beforeEach(async () => {
  await initI18n("ar");
  applyLanguage("ar");
  window.pywebview = { api: { get_token: async () => "t" } };
});

test("switching to English flips direction and saves only the language", async () => {
  const fetchMock = vi.fn(async () => new Response(JSON.stringify({ lang: "ar", theme: "system" })));
  vi.stubGlobal("fetch", fetchMock);
  render(
    <AppSettingsProvider>
      <LangSwitch />
    </AppSettingsProvider>,
  );
  await userEvent.click(screen.getByRole("button", { name: "English" }));
  expect(document.documentElement.dir).toBe("ltr");
  expect(document.documentElement.lang).toBe("en");
  await waitFor(() => {
    const put = (fetchMock.mock.calls as unknown as [string, RequestInit][]).find(([, init]) => init?.method === "PUT");
    expect(JSON.parse(put![1].body as string)).toEqual({ lang: "en" });
  });
});

test("arabic is active by default with rtl", () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("{}")));
  render(
    <AppSettingsProvider>
      <LangSwitch />
    </AppSettingsProvider>,
  );
  expect(document.documentElement.dir).toBe("rtl");
  expect(screen.getByRole("button", { name: "العربية" })).toHaveAttribute("aria-pressed", "true");
});
