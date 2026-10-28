import { Unavailable } from "./Unavailable";

export type Tone = "neutral" | "warn" | "danger";

interface Props {
  id: string;
  label: string;
  value: string | null;
  unit?: string;
  detail?: string;
  tone?: Tone;
}

/** مربع رقم رئيسي؛ القيمة null تعني أن المصدر غير متاح. */
export function KpiTile({ id, label, value, unit, detail, tone = "neutral" }: Props) {
  return (
    <section className={`kpi kpi-${tone}`} data-testid={`kpi-${id}`} aria-label={label}>
      <h3>{label}</h3>
      {value === null ? (
        <Unavailable />
      ) : (
        <p className="kpi-value">
          <bdi>{value}</bdi>
          {unit ? <span className="kpi-unit">{unit}</span> : null}
        </p>
      )}
      {detail && value !== null ? <p className="kpi-detail">{detail}</p> : null}
    </section>
  );
}
