import { useTranslation } from "react-i18next";

import type { Preset, PresetId } from "../../lib/presets";
import { describeValue, targetName } from "./describe";

interface Props {
  presets: Preset[];
  active: Partial<Record<PresetId, string>>;
  helperRunning: boolean;
  busy: boolean;
  onApply: (id: PresetId) => void;
  onUndo: (batch: string) => void;
}

/** الأنماط بنقرة: ما سيتغير قبل التطبيق، والتراجع عن النمط كاملًا بنقرة. */
export function PresetsCard({ presets, active, helperRunning, busy, onApply, onUndo }: Props) {
  const { t } = useTranslation();

  return (
    <section className="card presets-card" aria-labelledby="presets-title">
      <header className="card-header">
        <h2 id="presets-title">{t("center.presets.title")}</h2>
      </header>
      <div className="preset-grid">
        {presets.map((preset) => {
          const changes = preset.items.filter((item) => item.will_change);
          const blocked = changes.filter((item) => item.needs_admin && !helperRunning).length;
          const batch = active[preset.id];
          return (
            <article key={preset.id} className="preset-tile" aria-labelledby={`preset-${preset.id}`}>
              <h3 id={`preset-${preset.id}`}>{t(`center.presets.${preset.id}.title`)}</h3>
              <p className="muted">{t(`center.presets.${preset.id}.desc`)}</p>
              <details>
                <summary>{t("center.presets.changes", { count: changes.length })}</summary>
                <ul className="preset-items">
                  {preset.items.map((item) => (
                    <li key={`${item.tweak}:${item.target}`} className={item.will_change ? "" : "muted"}>
                      <span>
                        {t(`center.items.${item.tweak}.title`)}
                        {item.target ? (
                          <>
                            {" · "}
                            <bdi>{targetName(item.target)}</bdi>
                          </>
                        ) : null}
                      </span>
                      <bdi>
                        {describeValue(t, item.tweak, item.current)} → {describeValue(t, item.tweak, item.value)}
                      </bdi>
                    </li>
                  ))}
                </ul>
              </details>
              {blocked > 0 ? (
                <p className="alert alert-info">{t("center.presets.needs_helper", { count: blocked })}</p>
              ) : null}
              <div className="actions">
                <button
                  type="button"
                  className="button-primary"
                  disabled={busy || changes.length === 0}
                  onClick={() => onApply(preset.id)}
                >
                  {changes.length === 0 ? t("center.presets.already") : t("center.presets.apply")}
                </button>
                {batch ? (
                  <button type="button" className="button-secondary" disabled={busy} onClick={() => onUndo(batch)}>
                    {t("center.presets.undo")}
                  </button>
                ) : null}
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
