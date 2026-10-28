import { ApiError, apiFetch } from "./api";

export type FlagValue = boolean | number | string;

export interface VramEstimate {
  weights_mb: number;
  mmproj_mb: number;
  kv_mb: number;
  overhead_mb: number;
  total_mb: number;
}

export interface Fit {
  estimate: VramEstimate;
  total_mb: number | null;
  free_mb: number | null;
  fits: boolean | null;
}

export interface Profile {
  id: string;
  version: number;
  binary: string;
  model: string;
  mmproj: string | null;
  host: string;
  port: number;
  load_timeout_s: number;
  flags: Record<string, FlagValue>;
  argv: string[];
  fit?: Fit | null;
}

export type SupervisorState = "stopped" | "starting" | "loading" | "ready" | "stopping" | "error";

export interface ServerSnapshot {
  state: SupervisorState;
  profile_id: string | null;
  version: number | null;
  pid: number | null;
  error_code: string | null;
  error_params: Record<string, unknown>;
  log_tail: string[];
}

export type ThermalEvent = "warn" | "stop" | "sensor_lost" | "recovered";

export interface ThermalAlert {
  event: ThermalEvent;
  temp_c: number | null;
}

/** الحالات التي لا يُسمح فيها بضغط تشغيل/إيقاف حتى تنتهي العملية الجارية */
export const BUSY_STATES: readonly SupervisorState[] = ["starting", "loading", "stopping"];

export const listProfiles = () => apiFetch<Profile[]>("/api/profiles");

export const getProfile = (id: string, version?: number) =>
  apiFetch<Profile>(`/api/profiles/${encodeURIComponent(id)}${version ? `?version=${version}` : ""}`);

export const saveProfile = (profile: Profile) =>
  apiFetch<Profile>(`/api/profiles/${encodeURIComponent(profile.id)}`, {
    method: "PUT",
    body: JSON.stringify(profile),
  });

export interface ImportResult {
  ids: string[];
  skipped: { pid: number; reason: string }[];
}

export const importRunning = () => apiFetch<ImportResult>("/api/profiles/import-running", { method: "POST" });

export const startServer = (id: string, version?: number) =>
  apiFetch<ServerSnapshot>("/api/servers/start", {
    method: "POST",
    body: JSON.stringify({ id, version }),
  });

export const stopServer = () => apiFetch<ServerSnapshot>("/api/servers/stop", { method: "POST" });

export const serverState = () => apiFetch<ServerSnapshot>("/api/servers/state");

export const fetchLogs = (lines = 2000) =>
  apiFetch<{ lines: string[] }>(`/api/logs?lines=${lines}`);

/** يحوّل رمز الخطأ من الخلفية إلى مفتاح ترجمة: server.port_in_use ← codes.server_port_in_use */
export function codeKey(code: string): string {
  return `codes.${code.replace(/\./g, "_")}`;
}

export function errorOf(error: unknown): { key: string; params: Record<string, unknown> } {
  if (error instanceof ApiError) return { key: codeKey(error.code), params: error.params };
  return { key: codeKey("network"), params: {} };
}
