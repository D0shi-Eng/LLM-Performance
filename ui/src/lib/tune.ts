import { apiFetch } from "./api";
import type { Summary } from "./bench";
import type { Profile } from "./control";

export type TrialStatus = "measured" | "skipped_no_fit" | "failed" | "cancelled";

export interface Trial {
  name: string;
  flags: Record<string, unknown>;
  estimate_mb: number;
  status: TrialStatus;
  vram_mb: number | null;
  gen_tps: Summary | null;
  prompt_tps: Summary | null;
  ttft_ms: Summary | null;
  error_code: string | null;
}

export interface TuneReport {
  profile_id: string;
  version: number;
  running: boolean;
  planned: number;
  trials: Trial[];
  recommended: string | null;
  drift_pct: number | null;
  drift_detected: boolean;
}

export const tuneStatus = () => apiFetch<TuneReport | null>("/api/tune/status");

export const runTune = (id: string, maxTrials: number, draftModel: string | null = null) =>
  apiFetch<{ running: boolean }>("/api/tune/run", {
    method: "POST",
    body: JSON.stringify({ id, max_trials: maxTrials, draft_model: draftModel }),
  });

export const cancelTune = () => apiFetch<{ running: boolean }>("/api/tune/cancel", { method: "POST" });

export const applyTune = (name: string) =>
  apiFetch<Profile>("/api/tune/apply", { method: "POST", body: JSON.stringify({ name }) });
