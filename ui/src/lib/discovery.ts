import { apiFetch } from "./api";

export interface DiscoveredServer {
  url: string;
  port: number;
  kind: string;
  process: string;
  pid: number;
  models: string[];
  loaded: string[];
  build: string | null;
  monitorable: boolean;
}

export interface Discovery {
  servers: DiscoveredServer[];
  watched: string;
}

export const scanServers = () => apiFetch<Discovery>("/api/discovery/scan", { method: "POST" });

export const watchServer = (url: string) =>
  apiFetch<Discovery>("/api/discovery/watch", { method: "POST", body: JSON.stringify({ url }) });
