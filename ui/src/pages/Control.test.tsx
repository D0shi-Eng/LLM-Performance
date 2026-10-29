import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import ar from "../i18n/ar.json";
import { initI18n } from "../i18n";
import { applyLanguage } from "../lib/language";
import type { Change, TweakView } from "../lib/tweaks";
import { Control } from "./Control";

const view = (
  id: string,
  kind: TweakView["kind"],
  value: TweakView["value"],
  extra: Partial<TweakView> = {},
): TweakView => ({
  id,
  category: "power",
  kind,
  target: "",
  value,
  requires_admin: false,
  requires_reboot: false,
  choices: [],
  bounds: null,
  error: null,
  ...extra,
});

const TWEAKS: TweakView[] = [
  view("power_plan", "choice", "381b4222-f694-41f0-9685-ff5bb260df2e", {
    choices: ["381b4222-f694-41f0-9685-ff5bb260df2e", "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"],
  }),
  view("game_mode", "toggle", false),
  view("hags", "toggle", null, { requires_admin: true, requires_reboot: true }),
  view("gpu_power_limit", "range", 180, {
    requires_admin: true,
    bounds: [150, 180, 180],
  }),
  view("startup_app", "toggle", true, { target: "user:Discord" }),
  view("process_priority", "choice", null, {
    target: "llama-server.exe",
    requires_admin: true,
  }),
];

const CHANGE: Change = {
  id: 7,
  tweak: "game_mode",
  target: "",
  before: null,
  after: true,
  at: 1_700_000_000,
  status: "applied",
  reverted_at: null,
  error: null,
  batch: null,
};

function mockBackend(running: boolean) {
  const posts: { path: string; body: unknown }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string, init?: RequestInit) => {
      if (init?.method === "POST") {
        posts.push({ path, body: JSON.parse(String(init.body)) });
        return new Response(JSON.stringify(CHANGE));
      }
      const bodies: Record<string, unknown> = {
        "/api/tweaks": TWEAKS,
        "/api/tweaks/history": [CHANGE],
        "/api/helper": { installed: running, running },
        "/api/presets": [],
      };
      return new Response(JSON.stringify(bodies[path]));
    }),
  );
  return posts;
}

beforeEach(async () => {
  await initI18n("ar");
  applyLanguage("ar");
  window.pywebview = { api: { get_token: async () => "t" } };
});

test("admin settings stay locked until deep control is active", async () => {
  mockBackend(false);
  render(<Control />);
  const hags = await screen.findByRole("switch", {
    name: ar.center.items.hags.title,
  });
  expect(hags).toBeDisabled();
  expect(screen.getByRole("switch", { name: ar.center.items.game_mode.title })).toBeEnabled();
  expect(screen.getByRole("button", { name: ar.center.helper.enable })).toBeEnabled();
});

test("toggling a user-level setting posts exactly that change", async () => {
  const posts = mockBackend(false);
  render(<Control />);
  await userEvent.click(
    await screen.findByRole("switch", {
      name: ar.center.items.game_mode.title,
    }),
  );
  await waitFor(() =>
    expect(posts).toContainEqual({
      path: "/api/tweaks/apply",
      body: { tweak: "game_mode", target: "", value: true },
    }),
  );
  expect(await screen.findByText(ar.center.applied)).toBeInTheDocument();
});

test("undo from history reverts by change id", async () => {
  const posts = mockBackend(true);
  render(<Control />);
  await userEvent.click(await screen.findByRole("button", { name: ar.center.history.revert }));
  await waitFor(() =>
    expect(posts).toContainEqual({
      path: "/api/tweaks/revert",
      body: { id: 7 },
    }),
  );
  expect(screen.getByRole("switch", { name: ar.center.items.hags.title })).toBeEnabled();
});
