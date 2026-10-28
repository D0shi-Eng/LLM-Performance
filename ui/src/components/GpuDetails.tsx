import { useTranslation } from "react-i18next";

import type { Gpu } from "../lib/telemetry";
import { Unavailable } from "./Unavailable";

interface Props {
  gpu: Gpu | null;
  format: (value: number, fractionDigits?: number) => string;
}

/** تفاصيل الكرت التي تفسّر الأداء: الترددات، المروحة، حد الطاقة، وأسباب الخفض. */
export function GpuDetails({ gpu, format }: Props) {
  const { t } = useTranslation();
  const limiters = gpu?.throttle.filter((reason) => reason !== "gpu_idle") ?? [];

  return (
    <section className="card detail-card" aria-labelledby="gpu-details-title">
      <h2 id="gpu-details-title">{t("gpu.title")}</h2>
      {gpu === null ? (
        <Unavailable />
      ) : (
        <>
          <bdi dir="ltr" className="ltr gpu-name">
            {gpu.name}
          </bdi>
          <dl className="metric-list">
            <Metric label={t("gpu.util")} value={`${format(gpu.util_pct)}%`} meter={gpu.util_pct} />
            <Metric label={t("gpu.core_clock")} value={`${format(gpu.clock_gr_mhz)} ${t("gpu.mhz")}`} />
            <Metric label={t("gpu.mem_clock")} value={`${format(gpu.clock_mem_mhz)} ${t("gpu.mhz")}`} />
            <Metric
              label={t("gpu.fan")}
              value={gpu.fan_pct === null ? t("common.unavailable") : `${format(gpu.fan_pct)}%`}
              meter={gpu.fan_pct ?? undefined}
            />
            <Metric
              label={t("gpu.power_limit")}
              value={`${format(gpu.power_w)} / ${format(gpu.power_limit_w)} W`}
              meter={(gpu.power_w / gpu.power_limit_w) * 100}
            />
          </dl>
          <h3 className="subhead">{t("gpu.throttle")}</h3>
          {limiters.length === 0 ? (
            <p className="muted">{t("gpu.no_throttle")}</p>
          ) : (
            <ul className="chips">
              {limiters.map((reason) => (
                <li key={reason} className="chip chip-warn">
                  {t(`bottleneck.${reason}`, { limit: format(gpu.power_limit_w) })}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </section>
  );
}

function Metric({ label, value, meter }: { label: string; value: string; meter?: number }) {
  return (
    <div className="metric">
      <dt>{label}</dt>
      <dd>
        <bdi>{value}</bdi>
        {meter === undefined ? null : (
          <span className="meter" aria-hidden="true">
            <span style={{ inlineSize: `${Math.min(100, Math.max(0, meter))}%` }} />
          </span>
        )}
      </dd>
    </div>
  );
}
