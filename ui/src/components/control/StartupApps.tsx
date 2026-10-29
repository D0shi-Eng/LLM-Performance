import { useTranslation } from "react-i18next";

import type { TweakValue, TweakView } from "../../lib/tweaks";
import { targetName } from "./describe";
import { Switch } from "./Switch";

interface Props {
  tweaks: TweakView[];
  helperRunning: boolean;
  busy: boolean;
  onApply: (tweak: string, target: string, value: TweakValue) => void;
}

/** برامج بدء التشغيل: تعطيل/تفعيل بنفس آلية مدير المهام، بلا حذف لأي عنصر. */
export function StartupApps({ tweaks, helperRunning, busy, onApply }: Props) {
  const { t } = useTranslation();
  const entries = tweaks.filter((tweak) => tweak.id === "startup_app");

  return (
    <section className="card" aria-labelledby="startup-title">
      <header className="card-header">
        <h2 id="startup-title">{t("center.startup.title")}</h2>
      </header>
      <p className="muted">{t("center.startup.desc")}</p>
      {entries.length === 0 ? (
        <p className="muted">{t("center.startup.empty")}</p>
      ) : (
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>{t("center.startup.name")}</th>
                <th>{t("center.startup.scope")}</th>
                <th>{t("center.startup.enabled")}</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => {
                const name = targetName(entry.target);
                const scope = entry.target.startsWith("machine:") ? "machine" : "user";
                return (
                  <tr key={entry.target}>
                    <td className="strong">
                      <bdi>{name}</bdi>
                    </td>
                    <td>{t(`center.startup.scope_${scope}`)}</td>
                    <td>
                      <Switch
                        label={name}
                        checked={entry.value === true}
                        disabled={busy || (entry.requires_admin && !helperRunning)}
                        onChange={(next) => onApply("startup_app", entry.target, next)}
                      />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
