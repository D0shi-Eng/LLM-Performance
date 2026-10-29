import { apiFetch } from "./api";

export interface GamesState {
  games: string[];
  free_vram: boolean;
  boost: boolean;
  running: string | null;
  freed_profile: string | null;
  boosted: boolean;
  presentmon: boolean;
}

export interface FrameStats {
  frames: number;
  duration_s: number;
  avg_fps: number;
  low_1_fps: number;
  low_01_fps: number;
  p50_ms: number;
  p99_ms: number;
  stutters: number;
}

export interface CaptureSession {
  file: string;
  process: string;
  started: string;
  state: "recording" | "ready" | "empty";
  stats: FrameStats | null;
  sensors: SensorSummary | null;
}

export interface SensorSummary {
  samples: number;
  gpu_temp_avg_c: number;
  gpu_temp_max_c: number;
  gpu_clock_avg_mhz: number;
  gpu_power_avg_w: number;
  gpu_util_avg_pct: number;
  throttled: boolean;
}

export interface SessionDetail {
  session: CaptureSession;
  series_ms: number[];
  curve: [number, number][];
}

export const CAPTURE_MIN_S = 5;
export const CAPTURE_MAX_S = 120;

export const fetchGames = () => apiFetch<GamesState>("/api/games");

export const saveGames = (changes: Partial<Pick<GamesState, "games" | "free_vram" | "boost">>) =>
  apiFetch<GamesState>("/api/games", { method: "PUT", body: JSON.stringify(changes) });

export const fetchSessions = () => apiFetch<CaptureSession[]>("/api/games/sessions");

export const fetchCandidates = () => apiFetch<string[]>("/api/games/candidates");

export const fetchSessionDetail = (file: string) =>
  apiFetch<SessionDetail>(`/api/games/sessions/${encodeURIComponent(file)}`);

export const startCapture = (process: string, seconds: number) =>
  apiFetch<{ file: string }>("/api/games/capture", {
    method: "POST",
    body: JSON.stringify({ process, seconds }),
  });

/** "20261029-210000" → "2026-10-29 21:00:00" بأرقام لاتينية كما هي. */
export function formatStamp(stamp: string): string {
  const match = /^(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})$/.exec(stamp);
  return match ? `${match[1]}-${match[2]}-${match[3]} ${match[4]}:${match[5]}:${match[6]}` : stamp;
}

export function changePct(before: number, after: number): number {
  return before ? ((after - before) / before) * 100 : 0;
}
