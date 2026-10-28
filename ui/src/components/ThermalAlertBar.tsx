import { useTranslation } from "react-i18next";

import type { ThermalAlert } from "../lib/control";

/** شريط ثابت أعلى الصفحة: أحمر عند الإيقاف، أصفر عند التحذير أو فقدان القراءة. */
export function ThermalAlertBar({ alert }: { alert: ThermalAlert | null }) {
  const { t } = useTranslation();
  if (!alert) return null;
  const tone = alert.event === "stop" ? "danger" : "warn";
  return (
    <div className={`thermal-bar thermal-${tone}`} role="alert">
      {t(`thermal.${alert.event}`, { temp: alert.temp_c ?? "—" })}
    </div>
  );
}
