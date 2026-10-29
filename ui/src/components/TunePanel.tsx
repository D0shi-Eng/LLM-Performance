import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import type { Summary } from "../lib/bench";
import { notifyProfilesChanged, useProfiles } from "../hooks/useProfiles";
import { errorOf } from "../lib/control";
import { applyTune, cancelTune, runTune, type TuneReport } from "../lib/tune";
import { NumberField } from "./NumberField";

interface Props {
  report: TuneReport | null;
  format: (value: number, fractionDigits?: number) => string;
}

// أساس + دفعتان + KV + سياق + MoE×2 + مسودة؛ مرشحو MoE والمسودة يظهرون عند الحاجة فقط
const MAX_TRIALS = 8;

/** الضبط التلقائي: تجربة فعلية لكل مرشح ثم توصية صادقة يمكن تطبيقها كنسخة جديدة. */
export function TunePanel({ report, format }: Props) {
  const { t } = useTranslation();
  const profiles = useProfiles();
  const [chosen, setChosen] = useState("");
  const [trials, setTrials] = useState(MAX_TRIALS);
  const [draft, setDraft] = useState("");
  const [notice, setNotice] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const running = report?.running ?? false;

  // الاختيار يبقى صالحًا: إن حُذف الملف المختار أو لم يُختر بعد نأخذ الأول
  useEffect(() => {
    if (!profiles.some((item) => item.id === chosen)) setChosen(profiles[0]?.id ?? "");
  }, [profiles, chosen]);

  const act = async (action: () => Promise<string | void>) => {
    setNotice(null);
    try {
      const text = await action();
      if (text) setNotice({ tone: "ok", text });
    } catch (error) {
      const { key, params } = errorOf(error);
      setNotice({ tone: "error", text: t(key, params) });
    }
  };

  const median = (summary: Summary | null, digits: number) => (summary ? format(summary.median, digits) : "—");
  const name = (value: string) => (value === "baseline" ? t("tune.names.baseline") : value);

  return (
    <section className="card" aria-labelledby="tune-title">
      <header className="card-header">
        <h2 id="tune-title">{t("tune.title")}</h2>
        {running && report ? (
          <span className="pill pill-loading" role="status">
            {t("tune.running", { n: report.trials.length + 1, total: report.planned })}
          </span>
        ) : null}
      </header>
      <div className="field-grid">
        <label className="field">
          <span>{t("tune.profile")}</span>
          <select value={chosen} disabled={running} onChange={(event) => setChosen(event.target.value)}>
            {profiles.map((item) => (
              <option key={item.id} value={item.id}>
                {item.id}
              </option>
            ))}
          </select>
        </label>
        <NumberField
          label={t("tune.trials")}
          value={trials}
          min={1}
          max={MAX_TRIALS}
          disabled={running}
          onChange={(value) => setTrials(value ?? 0)}
        />
        <label className="field">
          <span>{t("tune.draft")}</span>
          <input
            dir="ltr"
            value={draft}
            maxLength={400}
            disabled={running}
            placeholder={t("tune.draft_placeholder")}
            onChange={(event) => setDraft(event.target.value)}
          />
        </label>
      </div>
      <p className="muted">{t("tune.rules")}</p>
      <div className="actions">
        {running ? (
          <button
            type="button"
            className="button-danger"
            onClick={() => void act(async () => void (await cancelTune()))}
          >
            {t("tune.cancel")}
          </button>
        ) : (
          <button
            type="button"
            className="button-primary"
            disabled={!chosen || trials < 1 || trials > MAX_TRIALS}
            onClick={() => void act(async () => void (await runTune(chosen, trials, draft.trim() || null)))}
          >
            {t("tune.run")}
          </button>
        )}
      </div>
      {notice ? (
        <p className={`alert alert-${notice.tone}`} role={notice.tone === "error" ? "alert" : "status"}>
          {notice.text}
        </p>
      ) : null}

      {report && report.trials.length > 0 ? (
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>{t("tune.candidate")}</th>
                <th>{t("tune.estimate")}</th>
                <th>{t("tune.vram")}</th>
                <th>{t("lab.gen")}</th>
                <th>{t("lab.prompt")}</th>
                <th>{t("lab.ttft")}</th>
                <th aria-label={t("tune.apply")} />
              </tr>
            </thead>
            <tbody>
              {report.trials.map((trial) => (
                <tr key={trial.name} className={trial.name === report.recommended ? "row-recommended" : undefined}>
                  <td>
                    <bdi dir="ltr" className="ltr">
                      {name(trial.name)}
                    </bdi>
                    <span className={`pill pill-trial-${trial.status}`}>{t(`tune.status.${trial.status}`)}</span>
                    {trial.name === report.recommended ? (
                      <span className="chip verdict-improved">{t("tune.recommended")}</span>
                    ) : null}
                  </td>
                  <td className="num">{format(trial.estimate_mb)}</td>
                  <td className="num">{trial.vram_mb === null ? "—" : format(trial.vram_mb)}</td>
                  <td className="num strong">{median(trial.gen_tps, 1)}</td>
                  <td className="num">{median(trial.prompt_tps, 0)}</td>
                  <td className="num">{median(trial.ttft_ms, 0)}</td>
                  <td>
                    {trial.status === "measured" && trial.name !== "baseline" && !running ? (
                      <button
                        type="button"
                        className="button-link"
                        onClick={() =>
                          void act(async () => {
                            const saved = await applyTune(trial.name);
                            notifyProfilesChanged();
                            return t("tune.applied", { v: saved.version });
                          })
                        }
                      >
                        {t("tune.apply")}
                      </button>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      {report && !report.running && report.drift_detected ? (
        <p className="alert alert-error" role="alert">
          {t("tune.drift_detected", { pct: format(report.drift_pct ?? 0, 1) })}
        </p>
      ) : null}
      {report && !report.running && !report.drift_detected && report.drift_pct !== null ? (
        <p className="muted">{t("tune.drift_ok", { pct: format(report.drift_pct, 1) })}</p>
      ) : null}
      {report && !report.running && report.recommended === "baseline" ? (
        <p className="alert alert-ok" role="status">
          {t("tune.keep_current")}
        </p>
      ) : null}
    </section>
  );
}
