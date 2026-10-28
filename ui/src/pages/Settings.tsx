import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { errorOf } from "../lib/control";
import type { Digits } from "../lib/format";
import { applyLanguage } from "../lib/language";
import { type FullSettings, loadFullSettings, saveFullSettings } from "../lib/settings";

const MIN_STOP = 60;
const MAX_STOP = 85;

/** نفس قواعد الخلفية حتى يظهر الخطأ قبل الإرسال. */
export function validThresholds(warn: number, stop: number): boolean {
  return Number.isInteger(warn) && Number.isInteger(stop) && stop >= MIN_STOP && stop <= MAX_STOP && warn < stop;
}

interface Props {
  onDigits: (digits: Digits) => void;
}

export function Settings({ onDigits }: Props) {
  const { t } = useTranslation();
  const [draft, setDraft] = useState<FullSettings | null>(null);
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

  useEffect(() => {
    loadFullSettings().then(setDraft).catch(() => setDraft(null));
  }, []);

  if (!draft) return null;
  const valid = validThresholds(draft.warn_temp_c, draft.stop_temp_c);
  const update = (patch: Partial<FullSettings>) => setDraft({ ...draft, ...patch });

  const save = async () => {
    setMessage(null);
    try {
      const saved = await saveFullSettings(draft);
      applyLanguage(saved.lang);
      onDigits(saved.digits);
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
            <select value={draft.lang} onChange={(event) => update({ lang: event.target.value as FullSettings["lang"] })}>
              <option value="ar">{t("lang.ar")}</option>
              <option value="en">{t("lang.en")}</option>
            </select>
          </label>
          <label className="field">
            <span>{t("settings.digits")}</span>
            <select value={draft.digits} onChange={(event) => update({ digits: event.target.value as Digits })}>
              <option value="latn">{t("settings.latn")}</option>
              <option value="arab">{t("settings.arab")}</option>
            </select>
          </label>
        </div>

        <h3 className="subhead">{t("settings.thermal")}</h3>
        <div className="field-grid">
          <label className="field">
            <span>{t("settings.warn")}</span>
            <input
              type="number"
              dir="ltr"
              value={draft.warn_temp_c}
              onChange={(event) => update({ warn_temp_c: Number(event.target.value) })}
            />
          </label>
          <label className="field">
            <span>{t("settings.stop")}</span>
            <input
              type="number"
              dir="ltr"
              min={MIN_STOP}
              max={MAX_STOP}
              value={draft.stop_temp_c}
              onChange={(event) => update({ stop_temp_c: Number(event.target.value) })}
            />
          </label>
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
            checked={draft.allow_without_sensor}
            onChange={(event) => update({ allow_without_sensor: event.target.checked })}
          />
          <span>{t("settings.sensor")}</span>
        </label>
        {draft.allow_without_sensor ? (
          <p className="alert alert-error" role="alert">
            {t("settings.sensor_warning")}
          </p>
        ) : null}
        <div className="actions">
          <button type="button" className="button-primary" disabled={!valid} onClick={() => void save()}>
            {t("settings.save")}
          </button>
        </div>
        {message ? (
          <p className={`alert alert-${message.tone}`} role={message.tone === "error" ? "alert" : "status"}>
            {message.text}
          </p>
        ) : null}
      </section>
    </div>
  );
}
