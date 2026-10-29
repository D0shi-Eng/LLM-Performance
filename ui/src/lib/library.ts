import { apiFetch } from "./api";

export interface HubModel {
  id: string;
  downloads: number;
  likes: number;
}

export type Fit = "fits" | "tight" | "offload" | "too_big";

export interface HubFileView {
  path: string;
  size: number;
  fit: Fit;
}

export interface DownloadState {
  repo: string;
  path: string;
  total: number;
  done: number;
  speed_bps: number;
  status: "downloading" | "done" | "failed" | "cancelled";
  error: string | null;
  profile_id: string | null;
}

export const searchModels = (query: string) =>
  apiFetch<HubModel[]>(`/api/library/search?q=${encodeURIComponent(query)}`);

export const listFiles = (repo: string) =>
  apiFetch<HubFileView[]>(`/api/library/files?repo=${encodeURIComponent(repo)}`);

export const downloadState = () => apiFetch<DownloadState | null>("/api/library/download");

export const startDownload = (repo: string, path: string) =>
  apiFetch<DownloadState>("/api/library/download", { method: "POST", body: JSON.stringify({ repo, path }) });

export const cancelDownload = () => apiFetch<{ cancelled: boolean }>("/api/library/cancel", { method: "POST" });

const GIB = 1024 ** 3;

export function sizeGb(bytes: number): number {
  return bytes / GIB;
}
