import { apiFetch } from "./api";
import type { Change, TweakValue } from "./tweaks";

export type PresetId = "gaming" | "ai" | "privacy";

export interface PresetPreview {
  tweak: string;
  target: string;
  value: TweakValue;
  current: TweakValue;
  needs_admin: boolean;
  will_change: boolean;
  error: string | null;
}

export interface Preset {
  id: PresetId;
  items: PresetPreview[];
}

export interface PresetResult {
  batch: string;
  applied: number;
  items: { tweak: string; target: string; value: TweakValue; outcome: string }[];
}

export const fetchPresets = () => apiFetch<Preset[]>("/api/presets");

export const applyPreset = (id: PresetId) =>
  apiFetch<PresetResult>("/api/presets/apply", { method: "POST", body: JSON.stringify({ id }) });

export const revertPreset = (batch: string) =>
  apiFetch<{ reverted: number[]; skipped: number[] }>("/api/presets/revert", {
    method: "POST",
    body: JSON.stringify({ batch }),
  });

/** أحدث دفعة لكل نمط ما زال فيها تغيير مطبّق؛ زر التراجع يظهر لها فقط. */
export function activeBatches(history: Change[]): Partial<Record<PresetId, string>> {
  const result: Partial<Record<PresetId, string>> = {};
  const newestFirst = [...history].sort((a, b) => b.id - a.id);
  for (const change of newestFirst) {
    if (change.status !== "applied" || !change.batch) continue;
    const preset = change.batch.split("-")[0] as PresetId;
    result[preset] ??= change.batch;
  }
  return result;
}
