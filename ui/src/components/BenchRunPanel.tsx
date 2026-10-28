import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type BenchProgress, cancelBench, RUNNING_PHASES, runBench } from "../lib/bench";
import { errorOf, type ServerSnapshot } from "../lib/control";
import { NumberField } from "./NumberField";

interface Props {
  progress: BenchProgress | null;
  snapshot: ServerSnapshot | null;
}

const MAX_REPEATS = 20;

/** لوحة تشغيل القياس: الهدف، التكرارات، الوصف، والتقدم الحي. */
export function BenchRunPanel({ progress, snapshot }: Props) {
  const { t } = useTranslation();
  const managedReady = snapshot?.state === "ready";
  // الهدف يتبع حالة الخادم المُدار حتى يختار المستخدم بنفسه؛ عندها يثبت اختياره
  const [chosen, setChosen] = useState<"owned" | "external" | null>(null);
  const target = chosen ?? (managedReady ? "owned" : "external");
  const [repeats, setRepeats] = useState(5);
  const [label, setLabel] = useState("");
  const [problem, setProblem] = useState<{ key: string; params: Record<string, unknown> } | null>(null);
  const running = progress !== null && RUNNING_PHASES.includes(progress.phase);

  const start = async () => {
    setProblem(null);
    try {
      await runBench(target, label.trim(), repeats);
    } catch (error) {
      setProblem(errorOf(error));
    }
  };

  return (
    <section className="card" aria-labelledby="bench-run-title">
      <header className="card-header">
        <h2 id="bench-run-title">{t("lab.run_title")}</h2>
      </header>
      <div className="field-grid">
        <label className="field">
          <span>{t("lab.target")}</span>
          <select
            value={target}
            disabled={running}
            onChange={(event) => setChosen(event.target.value as "owned" | "external")}
          >
            <option value="owned">{t("lab.target_owned")}</option>
            <option value="external">{t("lab.target_external")}</option>
          </select>
        </label>
        <NumberField
          label={t("lab.repeats")}
          value={repeats}
          min={1}
          max={MAX_REPEATS}
          disabled={running}
          onChange={(value) => setRepeats(value ?? 0)}
        />
        <label className="field">
          <span>{t("lab.label")}</span>
          <input value={label} maxLength={80} disabled={running} onChange={(event) => setLabel(event.target.value)} />
        </label>
      </div>
      <p className="muted">{t("lab.rules")}</p>
      <div className="actions">
        {running ? (
          <button type="button" className="button-danger" onClick={() => void cancelBench()}>
            {t("lab.cancel")}
          </button>
        ) : (
          <button
            type="button"
            className="button-primary"
            disabled={repeats < 1 || repeats > MAX_REPEATS}
            onClick={() => void start()}
          >
            {t("lab.run")}
          </button>
        )}
        {progress ? (
          <span className={`pill ${running ? "pill-loading" : `pill-bench-${progress.phase}`}`} role="status">
            {t(`lab.phase.${progress.phase}`, {
              temp: progress.temp_c ?? "—",
              case: progress.case_index + 1,
              cases: progress.case_count,
              i: progress.iteration,
              n: progress.repeats,
            })}
          </span>
        ) : null}
      </div>
      {problem ? (
        <p className="alert alert-error" role="alert">
          {t(problem.key, problem.params)}
        </p>
      ) : null}
    </section>
  );
}
