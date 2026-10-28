import { render, screen } from "@testing-library/react";

import ar from "../i18n/ar.json";
import { initI18n } from "../i18n";
import { applyLanguage } from "../lib/language";
import type { Gpu, Sample } from "../lib/telemetry";
import { Overview } from "./Overview";

// uPlot يحتاج canvas حقيقيًا؛ نستبدله ببديل صامت في jsdom
vi.mock("uplot", () => ({
  default: class {
    setData() {}
    setSize() {}
    destroy() {}
  },
}));

const gpu = (overrides: Partial<Gpu> = {}): Gpu => ({
  name: "NVIDIA GeForce RTX 5060 Ti",
  util_pct: 96,
  vram_used_mb: 7400,
  vram_total_mb: 16311,
  temp_c: 62,
  power_w: 156.2,
  power_limit_w: 180,
  clock_gr_mhz: 2790,
  clock_mem_mhz: 13801,
  fan_pct: 57,
  throttle: [],
  bottleneck: null,
  ...overrides,
});

const sample = (overrides: Partial<Sample> = {}): Sample => ({
  t: 10,
  gpu: gpu(),
  host: { cpu_pct: 12.5, cpu_per_core: [10, 15], ram_used_mb: 30000, ram_total_mb: 32452, swap_used_mb: 515 },
  server: {
    status: "ready",
    ownership: "external",
    base_url: "http://127.0.0.1:8080",
    build: "b10683-d8f26eec7",
    model_alias: "bonsai-2-27b",
    n_ctx: 16384,
    slots_busy: 1,
    gen_tok_s: 41.25,
    prompt_tok_s_avg: null,
    n_tokens_max: null,
    metrics_enabled: false,
  },
  ...overrides,
});

const renderOverview = (latest: Sample) =>
  render(<Overview samples={[latest]} latest={latest} digits="latn" />);

beforeEach(async () => {
  await initI18n("ar");
  applyLanguage("ar");
});

test("shows power-cap banner in Arabic", () => {
  renderOverview(sample({ gpu: gpu({ throttle: ["sw_power_cap"], bottleneck: "sw_power_cap" }) }));
  const expected = ar.bottleneck.sw_power_cap.replace("{{limit}}", "180");
  expect(screen.getByRole("status")).toHaveTextContent(expected);
});

test("hides banner when no bottleneck", () => {
  renderOverview(sample());
  expect(screen.queryByRole("status")).toBeNull();
});

test("gpu unavailable shows placeholder", () => {
  renderOverview(sample({ gpu: null }));
  expect(screen.getAllByText(ar.common.unavailable).length).toBeGreaterThanOrEqual(4);
});

test("technical strings are isolated ltr", () => {
  renderOverview(sample());
  const build = screen.getByText("b10683-d8f26eec7");
  expect(build.closest('bdi[dir="ltr"]')).not.toBeNull();
});

test("chart container stays ltr in rtl page", () => {
  const { container } = renderOverview(sample());
  const charts = container.querySelectorAll(".chart-canvas");
  expect(charts.length).toBe(2);
  charts.forEach((chart) => expect(chart).toHaveAttribute("dir", "ltr"));
});

test("metrics disabled notice and external badge", () => {
  renderOverview(sample());
  expect(screen.getByText(ar.server.metrics_disabled)).toBeInTheDocument();
  expect(screen.getByText(ar.server.ownership.external)).toBeInTheDocument();
});

test("generation speed tile formats value", () => {
  renderOverview(sample());
  expect(screen.getByTestId("kpi-gen_tok_s")).toHaveTextContent("41.3");
});

test("idle server shows last request average instead of zero", () => {
  const idle = sample();
  idle.server = { ...idle.server, slots_busy: 0, gen_tok_s: 0, last_gen_tok_s: 44.6 };
  renderOverview(idle);
  const tile = screen.getByTestId("kpi-gen_tok_s");
  expect(tile).toHaveTextContent("44.6");
  expect(tile).toHaveTextContent(ar.kpi.idle_last);
});

test("busy server shows live speed with generating label", () => {
  renderOverview(sample());
  expect(screen.getByTestId("kpi-gen_tok_s")).toHaveTextContent(ar.kpi.generating);
});
