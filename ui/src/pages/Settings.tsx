import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { NumberField } from "../components/NumberField";
import { useAppSettings } from "../hooks/useAppSettings";
import type { Lang } from "../i18n";
import { errorOf } from "../lib/control";
import { loadThermalSettings, saveThermalSettings, type ThermalSettings } from "../lib/settings";
import type { Theme } from "../lib/theme";

const MIN_STOP = 60;
const MAX_STOP = 85;

/** نفس قواعد الخلفية حتى يظهر الخطأ قبل الإرسال. */
export function validThresholds(warn: number, stop: number): boolean {
  return Number.isInteger(warn) && Number.isInteger(stop) && stop >= MIN_STOP && stop <= MAX_STOP && warn < stop;
}

/**
 * اللغة والمظهر يُطبّقان فورًا من المصدر المشترك (مثل الشريط العلوي تمامًا)؛
 * زر الحفظ للحماية الحرارية فقط، فلا يعيد أي قيمة قديمة للغة.
 */
export function Settings() {
  const { t } = useTranslation();
  const { lang, theme, setLang, setTheme } = useAppSettings();
  const [thermal, setThermal] = useState<ThermalSettings | null>(null);
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

  useEffect(() => {
    loadThermalSettings().then(setThermal).catch(() => setThermal(null));
  }, []);

  const valid = thermal ? validThresholds(thermal.warn_temp_c, thermal.stop_temp_c) : false;
  const update = (patch: Partial<ThermalSettings>) => thermal && setThermal({ ...thermal, ...patch });

  const save = async () => {
    if (!thermal) return;
    setMessage(null);
    try {
      setThermal(await saveThermalSettings(thermal));
      setMessage({ tone: "ok", text: t("settings.saved") });
    } catch (error) {
      const { key, params } = errorOf(error);
      setMessage({ tone: "error", text: t(key, params) });
    }
  };

  return (
    <div className="page page-settings">
      <section className="card settings-card" aria-labelledby="settings-title">
        <h2 id="settings-title">{t("settings.title")}</h2>
        <div className="field-grid">
          <label className="field">
            <span>{t("settings.language")}</span>
            <select value={lang} onChange={(event) => setLang(event.target.value as Lang)}>
              <option value="ar">{t("lang.ar")}</option>
              <option value="en">{t("lang.en")}</option>
            </select>
          </label>
          <label className="field">
            <span>{t("theme.label")}</span>
            <select value={theme} onChange={(event) => setTheme(event.target.value as Theme)}>
              <option value="system">{t("theme.system")}</option>
              <option value="light">{t("theme.light")}</option>
              <option value="dark">{t("theme.dark")}</option>
            </select>
          </label>
        </div>
        <p className="muted">{t("settings.instant")}</p>

        {thermal ? (
          <>
            <h3 className="subhead">{t("settings.thermal")}</h3>
            <div className="field-grid">
              <NumberField
                label={t("settings.warn")}
                value={thermal.warn_temp_c}
                onChange={(value) => update({ warn_temp_c: value ?? 0 })}
              />
              <NumberField
                label={t("settings.stop")}
                value={thermal.stop_temp_c}
                min={MIN_STOP}
                max={MAX_STOP}
                onChange={(value) => update({ stop_temp_c: value ?? 0 })}
              />
            </div>
            <p className="muted">{t("settings.thermal_hint")}</p>
            {valid ? null : (
              <p className="alert alert-error" role="alert">
                {t("settings.invalid")}
              </p>
            )}
            <label className="toggle">
              <input
                type="checkbox"
                checked={thermal.allow_without_sensor}
                onChange={(event) => update({ allow_without_sensor: event.target.checked })}
              />
              <span>{t("settings.sensor")}</span>
            </label>
            {thermal.allow_without_sensor ? (
              <p className="alert alert-error" role="alert">
                {t("settings.sensor_warning")}
              </p>
            ) : null}
            <div className="actions">
              <button type="button" className="button-primary" disabled={!valid} onClick={() => void save()}>
                {t("settings.save")}
              </button>
            </div>
          </>
        ) : null}
        {message ? (
          <p className={`alert alert-${message.tone}`} role={message.tone === "error" ? "alert" : "status"}>
            {message.text}
          </p>
        ) : null}
      </section>
    </div>
  );
}
