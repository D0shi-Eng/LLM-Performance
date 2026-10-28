import { apiFetch } from "./api";

export interface Advice {
  code: string;
  severity: "warn" | "info";
  params: Record<string, unknown>;
  action: string | null;
}

export const fetchAdvice = () => apiFetch<Advice[]>("/api/advisor");

export const applyAdvice = (action: string) =>
  apiFetch<Advice[]>("/api/advisor/apply", { method: "POST", body: JSON.stringify({ action }) });
