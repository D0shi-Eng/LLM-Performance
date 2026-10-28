import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import ar from "../i18n/ar.json";
import { initI18n } from "../i18n";
import { applyLanguage } from "../lib/language";
import { AdvisorPanel } from "./AdvisorPanel";

const advice = [
  { code: "power.balanced_plan", severity: "warn", params: {}, action: "power_plan_high" },
  { code: "ram.below_rated", severity: "warn", params: { configured: 4800, rated: 6000 }, action: null },
];

beforeEach(async () => {
  await initI18n("ar");
  applyLanguage("ar");
  window.pywebview = { api: { get_token: async () => "t" } };
});

test("renders translated advice with its numbers", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(advice))));
  render(<AdvisorPanel />);
  const expected = ar.advisor.items.ram_below_rated.replace("{{configured}}", "4800").replace("{{rated}}", "6000");
  // القيم معزولة بعلامات اتجاه غير مرئية؛ نقارن النص بعد إزالتها
  const visible = (text: string) => text.replace(/[\u2066-\u2069]/g, "");
  await waitFor(() =>
    expect(screen.getByText((content) => visible(content) === visible(expected))).toBeInTheDocument(),
  );
});

test("one-click action posts and refreshes the list", async () => {
  const fetchMock = vi.fn(async (url: string) =>
    new Response(JSON.stringify(url === "/api/advisor/apply" ? [advice[1]] : advice)),
  );
  vi.stubGlobal("fetch", fetchMock);
  render(<AdvisorPanel />);
  await userEvent.click(await screen.findByRole("button", { name: ar.advisor.actions.power_plan_high }));
  await waitFor(() =>
    expect(screen.queryByRole("button", { name: ar.advisor.actions.power_plan_high })).toBeNull(),
  );
  const applyCall = (fetchMock.mock.calls as unknown as [string, RequestInit][]).find(
    ([url]) => url === "/api/advisor/apply",
  );
  expect(JSON.parse(applyCall![1].body as string)).toEqual({ action: "power_plan_high" });
});
