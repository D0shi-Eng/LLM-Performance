import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import ar from "../i18n/ar.json";
import { initI18n } from "../i18n";
import { applyLanguage } from "../lib/language";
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
  const onChange = vi.fn();
  render(<ThemeSwitch theme="system" onChange={onChange} />);
  await userEvent.click(screen.getByRole("button", { name: ar.theme.dark }));
  expect(document.documentElement.dataset.theme).toBe("dark");
  expect(onChange).toHaveBeenCalledWith("dark");
  const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
  expect(JSON.parse(init.body as string)).toEqual({ theme: "dark" });
});

test("system removes the override", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("{}")));
  document.documentElement.dataset.theme = "light";
  render(<ThemeSwitch theme="light" onChange={() => undefined} />);
  await userEvent.click(screen.getByRole("button", { name: ar.theme.system }));
  expect(document.documentElement.dataset.theme).toBeUndefined();
});
