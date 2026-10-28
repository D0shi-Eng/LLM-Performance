import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import ar from "../i18n/ar.json";
import { initI18n } from "../i18n";
import type { ServerSnapshot } from "../lib/control";
import { applyLanguage } from "../lib/language";
import { ServerControls } from "./ServerControls";

const profile = {
  id: "bonsai2-27b",
  version: 2,
  binary: "llama-server.exe",
  model: "m.gguf",
  mmproj: null,
  host: "127.0.0.1",
  port: 8090,
  load_timeout_s: 180,
  flags: {},
  argv: [],
};

const snapshot = (state: ServerSnapshot["state"], extra: Partial<ServerSnapshot> = {}): ServerSnapshot => ({
  state,
  profile_id: null,
  version: null,
  pid: null,
  error_code: null,
  error_params: {},
  log_tail: [],
  ...extra,
});

beforeEach(async () => {
  await initI18n("ar");
  applyLanguage("ar");
  window.pywebview = { api: { get_token: async () => "t" } };
});

test("vram refusal is shown translated with its numbers", async () => {
  const body = { error: { code: "vram.insufficient", params: { need_mb: 18000, free_mb: 14000 } } };
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(body), { status: 409 })));
  render(<ServerControls snapshot={snapshot("stopped")} profile={profile} />);
  await userEvent.click(screen.getByRole("button", { name: ar.control.start }));
  const expected = ar.codes.vram_insufficient.replace("{{need_mb}}", "18000").replace("{{free_mb}}", "14000");
  await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent(expected));
});

test("start sends the pinned profile version", async () => {
  const fetchMock = vi.fn(async () => new Response(JSON.stringify(snapshot("starting")), { status: 202 }));
  vi.stubGlobal("fetch", fetchMock);
  render(<ServerControls snapshot={snapshot("stopped")} profile={profile} />);
  await userEvent.click(screen.getByRole("button", { name: ar.control.start }));
  const calls = fetchMock.mock.calls as unknown as [string, RequestInit][];
  const start = calls.find(([url]) => url === "/api/servers/start");
  expect(start).toBeDefined();
  expect(JSON.parse(start![1].body as string)).toEqual({ id: "bonsai2-27b", version: 2 });
});

test("stop button is disabled while loading", () => {
  render(<ServerControls snapshot={snapshot("loading")} profile={profile} />);
  expect(screen.getByRole("button", { name: ar.control.stop })).toBeDisabled();
});

test("crash snapshot explains the failure", () => {
  render(
    <ServerControls snapshot={snapshot("error", { error_code: "vram.out_of_memory" })} profile={profile} />,
  );
  expect(screen.getByRole("alert")).toHaveTextContent(ar.codes.vram_out_of_memory);
});
