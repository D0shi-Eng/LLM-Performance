import type { Lang } from "../i18n";
import { apiFetch } from "./api";
import type { Digits } from "./format";

export interface Settings {
  lang: Lang;
  digits: Digits;
}

export const loadSettings = () => apiFetch<Settings>("/api/settings");

export const saveSettings = (settings: Settings) =>
  apiFetch<Settings>("/api/settings", { method: "PUT", body: JSON.stringify(settings) });
