import { useTranslation } from "react-i18next";

import { PLAN_NAMES, type TweakValue, type TweakView } from "../../lib/tweaks";
import { PowerLimit } from "./PowerLimit";
import { Switch } from "./Switch";

interface Props {
  group: keyof typeof GROUPS;
  tweaks: TweakView[];
  helperRunning: boolean;
  busy: boolean;
  onApply: (tweak: string, target: string, value: TweakValue) => void;
}

// كل مجموعة = بطاقة؛ الإعداد يظهر في مجموعته فقط
const GROUPS = {
  system: [
    "power_plan",
    "gpu_power_limit",
    "game_mode",
    "hags",
    "power_throttling",
    "background_apps",
    "game_capture",
    "visual_effects_performance",
  ],
  privacy: [
    "telemetry",
    "advertising_id",
    "tailored_experiences",
    "promoted_apps",
    "search_web_results",
    "copilot",
    "widgets",
    "activity_history",
  ],
} as const;

/** بطاقة مجموعة إعدادات: مفتاح، اختيار، أو منزلق حسب نوع كل إعداد. */
export function SystemTweaks({ group, tweaks, helperRunning, busy, onApply }: Props) {
  const { t } = useTranslation();
  const byId = new Map(tweaks.map((tweak) => [tweak.id, tweak]));

  return (
    <section className="card" aria-labelledby={`${group}-title`}>
      <header className="card-header">
        <h2 id={`${group}-title`}>{t(`center.groups.${group}`)}</h2>
      </header>
      {group === "privacy" ? <p className="muted">{t("center.groups.privacy_desc")}</p> : null}
      <ul className="tweak-list">
        {GROUPS[group].map((id) => {
          const tweak = byId.get(id);
          if (!tweak) return null;
          const locked = busy || (tweak.requires_admin && !helperRunning);
          return (
            <li key={id} className="tweak-row">
              <div className="tweak-text">
                <strong>{t(`center.items.${id}.title`)}</strong>
                <span className="muted">{t(`center.items.${id}.desc`)}</span>
                <span className="tweak-badges">
                  {tweak.requires_admin ? <span className="pill">{t("center.needs_admin")}</span> : null}
                  {tweak.requires_reboot ? <span className="pill">{t("center.needs_reboot")}</span> : null}
                </span>
              </div>
              <div className="tweak-control">{renderControl(tweak, locked)}</div>
            </li>
          );
        })}
      </ul>
    </section>
  );

  function renderControl(tweak: TweakView, locked: boolean) {
    if (tweak.error) return <span className="muted">{t(`codes.${tweak.error.replace(/\./g, "_")}`)}</span>;
    if (tweak.kind === "toggle") {
      return (
        <Switch
          label={t(`center.items.${tweak.id}.title`)}
          checked={tweak.value === true}
          disabled={locked}
          onChange={(next) => onApply(tweak.id, "", next)}
        />
      );
    }
    if (tweak.kind === "range" && tweak.bounds && typeof tweak.value === "number") {
      return (
        <PowerLimit
          value={tweak.value}
          bounds={tweak.bounds}
          disabled={locked}
          onApply={(watts) => onApply(tweak.id, "", watts)}
        />
      );
    }
    const current = String(tweak.value ?? "");
    const options = tweak.choices.includes(current) ? tweak.choices : [...tweak.choices, current];
    return (
      <select
        aria-label={t(`center.items.${tweak.id}.title`)}
        value={current}
        disabled={locked}
        onChange={(event) => onApply(tweak.id, "", event.target.value)}
      >
        {options.map((choice) => (
          <option key={choice} value={choice}>
            {PLAN_NAMES[choice] ? t(`center.plans.${PLAN_NAMES[choice]}`) : choice}
          </option>
        ))}
      </select>
    );
  }
}
