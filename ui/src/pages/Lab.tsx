import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { BenchRunPanel } from "../components/BenchRunPanel";
import { CompareView } from "../components/CompareView";
import { RunsTable } from "../components/RunsTable";
import { TunePanel } from "../components/TunePanel";
import { useFormat } from "../hooks/useFormat";
import { type BenchProgress, type Comparison, compareRuns, listRuns, type BenchRun } from "../lib/bench";
import { errorOf, type ServerSnapshot } from "../lib/control";
import type { Digits } from "../lib/format";
import type { TuneReport } from "../lib/tune";

interface Props {
  digits: Digits;
  progress: BenchProgress | null;
  snapshot: ServerSnapshot | null;
  tune: TuneReport | null;
}

/** المختبر: قياس جديد، سجل النتائج، ومقارنة قياسين بحكم صادق. */
export function Lab({ digits, progress, snapshot, tune }: Props) {
  const { t } = useTranslation();
  const format = useFormat(digits);
  const [runs, setRuns] = useState<BenchRun[]>([]);
  const [selected, setSelected] = useState<number[]>([]);
  const [comparison, setComparison] = useState<{ result: Comparison; a: BenchRun; b: BenchRun } | null>(null);
  const [problem, setProblem] = useState<{ key: string; params: Record<string, unknown> } | null>(null);
  const lastPhase = useRef(progress?.phase);

  const refresh = useCallback(() => {
    listRuns().then(setRuns).catch(() => setRuns([]));
  }, []);

  useEffect(refresh, [refresh]);

  // عند انتهاء أي قياس نحدّث الجدول تلقائيًا
  useEffect(() => {
    const phase = progress?.phase;
    if (phase !== lastPhase.current && (phase === "completed" || phase === "cancelled" || phase === "failed")) {
      refresh();
    }
    lastPhase.current = phase;
  }, [progress, refresh]);

  const toggle = (id: number) =>
    setSelected((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id].slice(-2),
    );

  const compare = async () => {
    setProblem(null);
    const [first, second] = [...selected].sort((x, y) => x - y);
    try {
      const result = await compareRuns(first, second);
      const a = runs.find((run) => run.id === first)!;
      const b = runs.find((run) => run.id === second)!;
      setComparison({ result, a, b });
    } catch (error) {
      setProblem(errorOf(error));
    }
  };

  return (
    <div className="page page-lab">
      <div className="lab-top">
        <BenchRunPanel progress={progress} snapshot={snapshot} />
        <TunePanel report={tune} format={format} />
      </div>
      <section className="card" aria-labelledby="runs-title">
        <header className="card-header">
          <h2 id="runs-title">{t("lab.results")}</h2>
          <div className="toolbar">
            <span className="muted">{selected.length === 2 ? null : t("lab.select_two")}</span>
            <button
              type="button"
              className="button-secondary"
              disabled={selected.length !== 2}
              onClick={() => void compare()}
            >
              {t("lab.compare")}
            </button>
          </div>
        </header>
        {problem ? (
          <p className="alert alert-error" role="alert">
            {t(problem.key, problem.params)}
          </p>
        ) : null}
        <RunsTable runs={runs} selected={selected} onToggle={toggle} format={format} />
      </section>
      {comparison ? (
        <CompareView comparison={comparison.result} a={comparison.a} b={comparison.b} format={format} />
      ) : null}
    </div>
  );
}
