import type { Lang } from "../i18n";
import { apiFetch } from "./api";
import type { Digits } from "./format";
import type { Theme } from "./theme";

export interface Settings {
  lang: Lang;
  digits: Digits;
  theme?: Theme;
}

export interface FullSettings extends Settings {
  warn_temp_c: number;
  stop_temp_c: number;
  allow_without_sensor: boolean;
}

export const loadSettings = () => apiFetch<Settings>("/api/settings");

/** الخلفية تدمج التحديث الجزئي مع القيم الحالية، فتغيير اللغة لا يمس عتبات الحرارة. */
export const saveSettings = (settings: Settings) =>
  apiFetch<Settings>("/api/settings", { method: "PUT", body: JSON.stringify(settings) });

export const loadFullSettings = () => apiFetch<FullSettings>("/api/settings");

export const saveFullSettings = (settings: FullSettings) =>
  apiFetch<FullSettings>("/api/settings", { method: "PUT", body: JSON.stringify(settings) });
