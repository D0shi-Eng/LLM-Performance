import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { initI18n } from "../i18n";
import { applyLanguage } from "../lib/language";
import { LangSwitch } from "./LangSwitch";

beforeEach(async () => {
  await initI18n("ar");
  applyLanguage("ar");
  window.pywebview = { api: { get_token: async () => "t" } };
});

test("switching to English flips direction and saves settings", async () => {
  const fetchMock = vi.fn(async () => new Response(JSON.stringify({ lang: "en", digits: "latn" })));
  vi.stubGlobal("fetch", fetchMock);
  render(<LangSwitch digits="latn" />);

  await userEvent.click(screen.getByRole("button", { name: "English" }));

  expect(document.documentElement.dir).toBe("ltr");
  expect(document.documentElement.lang).toBe("en");
  const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
  expect(url).toBe("/api/settings");
  expect(init.method).toBe("PUT");
  expect(JSON.parse(init.body as string)).toEqual({ lang: "en", digits: "latn" });
  expect((init.headers as Record<string, string>)["X-LLMPerf-Token"]).toBe("t");
});

test("arabic is active by default with rtl", () => {
  render(<LangSwitch digits="latn" />);
  expect(document.documentElement.dir).toBe("rtl");
  expect(screen.getByRole("button", { name: "العربية" })).toHaveAttribute("aria-pressed", "true");
});
