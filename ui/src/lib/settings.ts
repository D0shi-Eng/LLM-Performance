import { apiFetch } from "./api";

/** إعدادات الحماية الحرارية فقط؛ اللغة والمظهر يديرهما AppSettingsProvider. */
export interface ThermalSettings {
  warn_temp_c: number;
  stop_temp_c: number;
  allow_without_sensor: boolean;
}

export const loadThermalSettings = () => apiFetch<ThermalSettings>("/api/settings");

/** يرسل حقول الحرارة وحدها؛ الخلفية تدمجها مع الباقي فلا تمس اللغة أو المظهر. */
export const saveThermalSettings = ({ warn_temp_c, stop_temp_c, allow_without_sensor }: ThermalSettings) =>
  apiFetch<ThermalSettings>("/api/settings", {
    method: "PUT",
    body: JSON.stringify({ warn_temp_c, stop_temp_c, allow_without_sensor }),
  });
