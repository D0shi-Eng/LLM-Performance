import { useTranslation } from "react-i18next";

import type { TweakValue, TweakView } from "../../lib/tweaks";

interface Props {
  tweaks: TweakView[];
  helperRunning: boolean;
  busy: boolean;
  onApply: (tweak: string, target: string, value: TweakValue) => void;
}

const MODES = ["automatic", "manual", "disabled"] as const;

/** خدمات ويندوز من قائمة آمنة فقط؛ التغيير يسري بعد إعادة التشغيل. */
export function ServicesCard({ tweaks, helperRunning, busy, onApply }: Props) {
  const { t } = useTranslation();
  const services = tweaks.filter((tweak) => tweak.id === "service_startup");

  return (
    <section className="card" aria-labelledby="services-title">
      <header className="card-header">
        <h2 id="services-title">{t("center.services.title")}</h2>
        <span className="pill">{t("center.needs_reboot")}</span>
      </header>
      <p className="muted">{t("center.services.desc")}</p>
      <ul className="tweak-list">
        {services.map((service) => (
          <li key={service.target} className="tweak-row">
            <div className="tweak-text">
              <strong>
                <bdi>{service.target}</bdi>
              </strong>
              <span className="muted">{t(`center.services.about.${service.target}`)}</span>
            </div>
            <select
              aria-label={service.target}
              value={String(service.value ?? "")}
              disabled={busy || !helperRunning}
              onChange={(event) => onApply("service_startup", service.target, event.target.value)}
            >
              {MODES.map((mode) => (
                <option key={mode} value={mode}>
                  {t(`center.services.modes.${mode}`)}
                </option>
              ))}
            </select>
          </li>
        ))}
      </ul>
    </section>
  );
}
