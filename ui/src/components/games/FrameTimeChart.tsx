import { useTranslation } from "react-i18next";

import type { SessionDetail } from "../../lib/games";

interface Props {
  details: SessionDetail[];
}

const WIDTH = 600;
const HEIGHT = 160;
const COLORS = ["var(--chart-1)", "var(--chart-2)"];

/** منحنى زمن الإطار لجلسة أو جلستين على نفس المحور؛ القمم = تقطيع محسوس. */
export function FrameTimeChart({ details }: Props) {
  const { t } = useTranslation();
  const series = details.filter((detail) => detail.series_ms.length > 1);
  if (series.length === 0) return null;
  // سقف المحور = أسوأ إطار في الجلسات المعروضة، فتظهر كل القمم ويُقارن الرسمان على نفس المقياس
  const top = Math.max(...series.flatMap((detail) => detail.series_ms), 1);

  return (
    <figure className="frame-chart">
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} preserveAspectRatio="none" role="img" aria-label={t("games.chart.label")}>
        {[0.25, 0.5, 0.75].map((ratio) => (
          <line key={ratio} x1={0} x2={WIDTH} y1={HEIGHT * ratio} y2={HEIGHT * ratio} className="chart-grid" />
        ))}
        {series.map((detail, index) => (
          <polyline
            key={detail.session.file}
            fill="none"
            stroke={COLORS[index % COLORS.length]}
            strokeWidth={1.5}
            vectorEffect="non-scaling-stroke"
            points={detail.series_ms
              .map((ms, i) => `${(i / (detail.series_ms.length - 1)) * WIDTH},${HEIGHT - (ms / top) * HEIGHT}`)
              .join(" ")}
          />
        ))}
      </svg>
      <figcaption className="chart-legend">
        <span className="muted">{t("games.chart.axis", { top: top.toFixed(1) })}</span>
        {series.map((detail, index) => (
          <span key={detail.session.file}>
            <span className="legend-dot" style={{ background: COLORS[index % COLORS.length] }} aria-hidden="true" />
            <bdi>{detail.session.started}</bdi>
          </span>
        ))}
      </figcaption>
    </figure>
  );
}
