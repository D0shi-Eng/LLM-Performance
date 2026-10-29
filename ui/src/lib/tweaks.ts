import { apiFetch } from "./api";

export type TweakValue = boolean | number | string | null;

export interface TweakView {
  id: string;
  category: string;
  kind: "toggle" | "choice" | "range";
  target: string;
  value: TweakValue;
  requires_admin: boolean;
  requires_reboot: boolean;
  choices: string[];
  bounds: [number, number, number] | null;
  error: string | null;
}

export interface Change {
  id: number;
  tweak: string;
  target: string;
  before: TweakValue;
  after: TweakValue;
  at: number;
  status: "applied" | "failed" | "reverted";
  reverted_at: number | null;
  error: string | null;
  batch: string | null;
}

export interface HelperStatus {
  installed: boolean;
  running: boolean;
}

/** خطط الطاقة المعروفة؛ أي خطة أخرى تُعرض بمعرّفها كما هو. */
export const PLAN_NAMES: Record<string, string> = {
  "381b4222-f694-41f0-9685-ff5bb260df2e": "balanced",
  "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c": "high",
  "a1841308-3542-4d2b-b34f-5bbd0f7d6b6d": "saver",
};

const post = <T>(path: string, body: unknown = {}) => apiFetch<T>(path, { method: "POST", body: JSON.stringify(body) });

export const fetchTweaks = () => apiFetch<TweakView[]>("/api/tweaks");
export const fetchHistory = () => apiFetch<Change[]>("/api/tweaks/history");
export const fetchHelper = () => apiFetch<HelperStatus>("/api/helper");

export const applyTweak = (tweak: string, target: string, value: TweakValue) =>
  post<Change>("/api/tweaks/apply", { tweak, target, value });

export const revertChange = (id: number) => post<Change>("/api/tweaks/revert", { id });
export const revertAll = () => post<{ reverted: number[] }>("/api/tweaks/revert-all");
export const createRestorePoint = () => post<{ outcome: string }>("/api/tweaks/restore-point");
export const enableHelper = () => post<{ started: boolean }>("/api/helper/enable");
export const disableHelper = () => post<{ started: boolean }>("/api/helper/disable");
