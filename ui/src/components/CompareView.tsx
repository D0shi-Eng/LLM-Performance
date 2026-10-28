import { useTranslation } from "react-i18next";

import type { BenchRun, Comparison, Summary, Verdict } from "../lib/bench";

interface Props {
  comparison: Comparison;
  a: BenchRun;
  b: BenchRun;
  format: (value: number, fractionDigits?: number) => string;
}

const METRICS = [
  { key: "gen_tps", label: "lab.gen", digits: 1 },
  { key: "prompt_tps", label: "lab.prompt", digits: 0 },
  { key: "ttft_ms", label: "lab.ttft", digits: 0 },
] as const;

/** عرض المقارنة: الحكم لكل مقياس، مع المدى الكامل حتى يرى المستخدم سبب الحكم. */
export function CompareView({ comparison, a, b, format }: Props) {
  const { t } = useTranslation();
  const range = (summary: Summary, digits: number) =>
    t("lab.range", {
      median: format(summary.median, digits),
      p10: format(summary.p10, digits),
      p90: format(summary.p90, digits),
    });

  return (
    <section className="card" aria-labelledby="compare-title">
      <h2 id="compare-title">
        {t("lab.compare_title", { a: a.label, b: b.label })}
      </h2>
      {comparison.mismatches.length > 0 ? (
        <p className="alert alert-error" role="alert">
          {t("lab.invalid", { fields: comparison.mismatches.join("، ") })}
        </p>
      ) : null}
      {!comparison.valid && comparison.mismatches.length === 0 ? (
        <p className="alert alert-error" role="alert">
          {t("lab.incomplete")}
        </p>
      ) : null}
      {comparison.cases.map((item) => (
        <div key={`${item.case.prompt_tokens}-${item.case.gen_tokens}`} className="compare-case">
          <h3 className="subhead">
            {t("lab.case_value", { prompt: format(item.case.prompt_tokens), gen: format(item.case.gen_tokens) })}
          </h3>
          <div className="compare-grid">
            {METRICS.map((metric) => (
              <div key={metric.key} className="compare-metric">
                <div className="compare-head">
                  <span>{t(metric.label)}</span>
                  <VerdictChip verdict={item[metric.key]} />
                </div>
                <p className="muted">
                  <bdi>{a.label}</bdi>: {range(item.before[metric.key], metric.digits)}
                </p>
                <p className="muted">
                  <bdi>{b.label}</bdi>: {range(item.after[metric.key], metric.digits)}
                </p>
              </div>
            ))}
          </div>
        </div>
      ))}
      <p className="muted">{t("lab.ttft_note")}</p>
    </section>
  );
}

function VerdictChip({ verdict }: { verdict: Verdict }) {
  const { t } = useTranslation();
  return <span className={`chip verdict-${verdict}`}>{t(`lab.verdict.${verdict}`)}</span>;
}
