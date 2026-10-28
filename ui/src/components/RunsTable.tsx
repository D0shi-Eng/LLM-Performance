import { useTranslation } from "react-i18next";

import type { BenchRun } from "../lib/bench";

interface Props {
  runs: BenchRun[];
  selected: number[];
  onToggle: (id: number) => void;
  format: (value: number, fractionDigits?: number) => string;
}

/** جدول النتائج: سطر لكل حالة قياس، والقياس نفسه يُحدد للمقارنة. */
export function RunsTable({ runs, selected, onToggle, format }: Props) {
  const { t, i18n } = useTranslation();
  if (runs.length === 0) return <p className="muted">{t("lab.empty")}</p>;
  const when = (seconds: number) =>
    new Date(seconds * 1000).toLocaleString(i18n.language === "ar" ? "ar-u-nu-latn" : "en", {
      dateStyle: "short",
      timeStyle: "short",
    });

  return (
    <div className="table-scroll">
      <table className="data-table">
        <thead>
          <tr>
            <th aria-label={t("lab.compare")} />
            <th>{t("lab.label")}</th>
            <th>{t("lab.when")}</th>
            <th>{t("lab.case")}</th>
            <th>{t("lab.gen")}</th>
            <th>{t("lab.prompt")}</th>
            <th>{t("lab.ttft")}</th>
            <th>{t("lab.temps")}</th>
            <th>{t("lab.limiters")}</th>
          </tr>
        </thead>
        <tbody>
          {runs.map((run) => {
            const rows = run.cases.length > 0 ? run.cases : [null];
            return rows.map((result, index) => (
              <tr key={`${run.id}-${index}`} className={index === 0 ? "run-start" : undefined}>
                {index === 0 ? (
                  <>
                    <td rowSpan={rows.length}>
                      <input
                        type="checkbox"
                        aria-label={run.label}
                        checked={selected.includes(run.id)}
                        disabled={run.status !== "completed"}
                        onChange={() => onToggle(run.id)}
                      />
                    </td>
                    <td rowSpan={rows.length}>
                      <bdi>{run.label}</bdi>
                      <span className={`pill pill-bench-${run.status}`}>{t(`lab.status.${run.status}`)}</span>
                    </td>
                    <td rowSpan={rows.length}>{when(run.created_at)}</td>
                  </>
                ) : null}
                {result ? (
                  <>
                    <td>
                      {t("lab.case_value", {
                        prompt: format(result.case.prompt_tokens),
                        gen: format(result.case.gen_tokens),
                      })}
                    </td>
                    <td className="num strong">{format(result.gen_tps.median, 1)}</td>
                    <td className="num">{format(result.prompt_tps.median, 0)}</td>
                    <td className="num">{format(result.ttft_ms.median, 0)}</td>
                  </>
                ) : (
                  <td colSpan={4} className="muted">
                    {run.error_code ? t(`codes.${run.error_code.replace(/\./g, "_")}`) : "—"}
                  </td>
                )}
                {index === 0 ? (
                  <>
                    <td rowSpan={rows.length} className="num">
                      <bdi dir="ltr">{`${run.temp_start_c ?? "—"} → ${run.temp_end_c ?? "—"} °C`}</bdi>
                    </td>
                    <td rowSpan={rows.length}>
                      {run.throttle_seen.length === 0
                        ? "—"
                        : run.throttle_seen.map((reason) => (
                            <span key={reason} className="chip chip-warn">
                              {reason}
                            </span>
                          ))}
                    </td>
                  </>
                ) : null}
              </tr>
            ));
          })}
        </tbody>
      </table>
    </div>
  );
}
