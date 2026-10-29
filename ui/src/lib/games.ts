import { apiFetch } from "./api";

export interface GamesState {
  games: string[];
  free_vram: boolean;
  running: string | null;
  freed_profile: string | null;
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
}

export const CAPTURE_MIN_S = 5;
export const CAPTURE_MAX_S = 120;

export const fetchGames = () => apiFetch<GamesState>("/api/games");

export const saveGames = (changes: Partial<Pick<GamesState, "games" | "free_vram">>) =>
  apiFetch<GamesState>("/api/games", { method: "PUT", body: JSON.stringify(changes) });

export const fetchSessions = () => apiFetch<CaptureSession[]>("/api/games/sessions");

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
