import { render, screen } from "@testing-library/react";

import ar from "../i18n/ar.json";
import { initI18n } from "../i18n";
import type { BenchRun, Comparison } from "../lib/bench";
import { applyLanguage } from "../lib/language";
import { CompareView } from "./CompareView";

const summary = (median: number) => ({ median, p10: median - 1, p90: median + 1 });
const caseResult = (gen: number) => ({
  case: { prompt_tokens: 4096, gen_tokens: 256 },
  ttft_ms: summary(800),
  prompt_tps: summary(5000),
  gen_tps: summary(gen),
});
const run = (label: string): BenchRun => ({
  id: 1, created_at: 0, label, target_url: "u", profile_id: "p", profile_version: 1, cases: [],
  skipped: [], temp_start_c: 40, temp_end_c: 60, throttle_seen: [], status: "completed", error_code: null,
});

beforeEach(async () => {
  await initI18n("ar");
  applyLanguage("ar");
});

test("shows verdicts per metric", () => {
  const comparison: Comparison = {
    mismatches: [],
    valid: true,
    cases: [{ case: { prompt_tokens: 4096, gen_tokens: 256 }, gen_tps: "improved", prompt_tps: "no_difference",
              ttft_ms: "no_difference", before: caseResult(40), after: caseResult(46) }],
  };
  render(<CompareView comparison={comparison} a={run("q4")} b={run("q8")} format={(v) => String(v)} />);
  expect(screen.getByText(ar.lab.verdict.improved)).toBeInTheDocument();
  expect(screen.getAllByText(ar.lab.verdict.no_difference)).toHaveLength(2);
  expect(screen.queryByRole("alert")).toBeNull();
});

test("warns when environment differs", () => {
  const comparison: Comparison = { mismatches: ["driver", "ram_mhz"], valid: false, cases: [] };
  render(<CompareView comparison={comparison} a={run("a")} b={run("b")} format={(v) => String(v)} />);
  expect(screen.getByRole("alert")).toHaveTextContent("driver");
  expect(screen.getByRole("alert")).toHaveTextContent("ram_mhz");
});
