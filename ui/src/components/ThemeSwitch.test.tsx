import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import ar from "../i18n/ar.json";
import { initI18n } from "../i18n";
import { applyLanguage } from "../lib/language";
import { AppSettingsProvider } from "../hooks/useAppSettings";
import { ThemeSwitch } from "./ThemeSwitch";

beforeEach(async () => {
  await initI18n("ar");
  applyLanguage("ar");
  window.pywebview = { api: { get_token: async () => "t" } };
  delete document.documentElement.dataset.theme;
});

test("dark sets data-theme and saves only the theme", async () => {
  const fetchMock = vi.fn(async () => new Response("{}"));
  vi.stubGlobal("fetch", fetchMock);
  render(
    <AppSettingsProvider>
      <ThemeSwitch />
    </AppSettingsProvider>,
  );
  await userEvent.click(screen.getByRole("button", { name: ar.theme.dark }));
  expect(document.documentElement.dataset.theme).toBe("dark");
  const put = (fetchMock.mock.calls as unknown as [string, RequestInit][]).find(([, init]) => init?.method === "PUT");
  expect(JSON.parse(put![1].body as string)).toEqual({ theme: "dark" });
});

test("system removes the override", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("{}")));
  document.documentElement.dataset.theme = "light";
  render(
    <AppSettingsProvider>
      <ThemeSwitch />
    </AppSettingsProvider>,
  );
  await userEvent.click(screen.getByRole("button", { name: ar.theme.system }));
  expect(document.documentElement.dataset.theme).toBeUndefined();
});
