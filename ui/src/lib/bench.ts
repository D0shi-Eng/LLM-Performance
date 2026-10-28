import { apiFetch } from "./api";

export interface BenchCase {
  prompt_tokens: number;
  gen_tokens: number;
}

export interface Summary {
  median: number;
  p10: number;
  p90: number;
}

export interface CaseResult {
  case: BenchCase;
  ttft_ms: Summary;
  prompt_tps: Summary;
  gen_tps: Summary;
}

export interface BenchRun {
  id: number;
  created_at: number;
  label: string;
  target_url: string;
  profile_id: string | null;
  profile_version: number | null;
  cases: CaseResult[];
  skipped: BenchCase[];
  temp_start_c: number | null;
  temp_end_c: number | null;
  throttle_seen: string[];
  status: "completed" | "cancelled" | "failed";
  error_code: string | null;
}

export type Verdict = "improved" | "regressed" | "no_difference";

export interface CaseComparison {
  case: BenchCase;
  ttft_ms: Verdict;
  prompt_tps: Verdict;
  gen_tps: Verdict;
  before: CaseResult;
  after: CaseResult;
}

export interface Comparison {
  mismatches: string[];
  cases: CaseComparison[];
  valid: boolean;
}

export type BenchPhase =
  | "preparing"
  | "cooling"
  | "warmup"
  | "measuring"
  | "completed"
  | "cancelled"
  | "failed";

export interface BenchProgress {
  phase: BenchPhase;
  case_index: number;
  case_count: number;
  iteration: number;
  repeats: number;
  temp_c: number | null;
}

export const RUNNING_PHASES: readonly BenchPhase[] = ["preparing", "cooling", "warmup", "measuring"];

export const listRuns = () => apiFetch<BenchRun[]>("/api/bench/runs");

export const runBench = (target: "owned" | "external", label: string, repeats: number) =>
  apiFetch<{ running: boolean }>("/api/bench/run", {
    method: "POST",
    body: JSON.stringify({ target, label, repeats }),
  });

export const cancelBench = () => apiFetch<{ running: boolean }>("/api/bench/cancel", { method: "POST" });

export const compareRuns = (a: number, b: number) =>
  apiFetch<Comparison>(`/api/bench/compare?a=${a}&b=${b}`);

/** مفتاح ثابت للحالة لمطابقة الحالات بين قياسين */
export const caseKey = (item: BenchCase) => `${item.prompt_tokens}:${item.gen_tokens}`;
