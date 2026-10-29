import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import ar from "../i18n/ar.json";
import { initI18n } from "../i18n";
import type { CaptureSession, GamesState } from "../lib/games";
import { applyLanguage } from "../lib/language";
import { Games } from "./Games";

const session = (file: string, avg: number, low: number): CaptureSession => ({
  file,
  process: "cs2.exe",
  started: file.slice(0, 15),
  state: "ready",
  stats: {
    frames: 1000,
    duration_s: 10,
    avg_fps: avg,
    low_1_fps: low,
    low_01_fps: low - 10,
    p50_ms: 7,
    p99_ms: 20,
    stutters: 3,
  },
  sensors: {
    samples: 10,
    gpu_temp_avg_c: 70,
    gpu_temp_max_c: 74,
    gpu_clock_avg_mhz: 2700,
    gpu_power_avg_w: 160,
    gpu_util_avg_pct: 97,
    throttled: false,
  },
});

function mockBackend(state: Partial<GamesState>, helperRunning: boolean) {
  const calls: { method: string; path: string; body: unknown }[] = [];
  const games: GamesState = {
    games: ["cs2.exe"],
    free_vram: false,
    boost: false,
    running: "cs2.exe",
    freed_profile: null,
    boosted: false,
    presentmon: true,
    ...state,
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string, init?: RequestInit) => {
      const method = init?.method ?? "GET";
      if (method !== "GET") calls.push({ method, path, body: JSON.parse(String(init?.body)) });
      const bodies: Record<string, unknown> = {
        "/api/games": games,
        "/api/games/sessions": [
          session("20261029-200000_cs2.exe.csv", 100, 60),
          session("20261029-210000_cs2.exe.csv", 110, 75),
        ],
        "/api/helper": { installed: helperRunning, running: helperRunning },
        "/api/games/capture": { file: "x" },
        "/api/games/candidates": ["indie.exe"],
      };
      return new Response(JSON.stringify(bodies[path]));
    }),
  );
  return calls;
}

beforeEach(async () => {
  await initI18n("ar");
  applyLanguage("ar");
  window.pywebview = { api: { get_token: async () => "t" } };
});

test("capture stays locked until deep control is active", async () => {
  mockBackend({}, false);
  render(<Games />);
  expect(await screen.findByText(ar.games.capture.needs_helper)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: ar.games.capture.start })).toBeDisabled();
});

test("capture posts the running game and duration", async () => {
  const calls = mockBackend({}, true);
  render(<Games />);
  const start = await screen.findByRole("button", { name: ar.games.capture.start });
  await waitFor(() => expect(start).toBeEnabled());
  await userEvent.click(start);
  await waitFor(() =>
    expect(calls).toContainEqual({
      method: "POST",
      path: "/api/games/capture",
      body: { process: "cs2.exe", seconds: 30 },
    }),
  );
});

test("adding a game saves the whole list", async () => {
  const calls = mockBackend({}, true);
  render(<Games />);
  await userEvent.type(await screen.findByLabelText(ar.games.list.placeholder), "eldenring.exe");
  await userEvent.click(screen.getByRole("button", { name: ar.games.list.add }));
  await waitFor(() =>
    expect(calls).toContainEqual({
      method: "PUT",
      path: "/api/games",
      body: { games: ["cs2.exe", "eldenring.exe"] },
    }),
  );
});

test("comparing two sessions shows the change in percent", async () => {
  mockBackend({}, true);
  render(<Games />);
  await userEvent.click(await screen.findByRole("checkbox", { name: "20261029-200000_cs2.exe.csv" }));
  await userEvent.click(screen.getByRole("checkbox", { name: "20261029-210000_cs2.exe.csv" }));
  const comparison = await screen.findByRole("list", { name: ar.games.sessions.compare });
  expect(comparison).toHaveTextContent("+10.0%");
  expect(comparison).toHaveTextContent("+25.0%");
});

test("detected game is added with one click", async () => {
  const calls = mockBackend({}, true);
  render(<Games />);
  await userEvent.click(await screen.findByRole("button", { name: /indie\.exe/ }));
  await waitFor(() =>
    expect(calls).toContainEqual({ method: "PUT", path: "/api/games", body: { games: ["cs2.exe", "indie.exe"] } }),
  );
});

test("boost switch saves the setting", async () => {
  const calls = mockBackend({}, true);
  render(<Games />);
  await userEvent.click(await screen.findByRole("switch", { name: ar.games.list.boost }));
  await waitFor(() => expect(calls).toContainEqual({ method: "PUT", path: "/api/games", body: { boost: true } }));
});
