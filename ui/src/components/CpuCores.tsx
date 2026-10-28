import { useTranslation } from "react-i18next";

import type { Host } from "../lib/telemetry";

interface Props {
  host: Host;
  format: (value: number, fractionDigits?: number) => string;
}

const HOT_CORE_PCT = 85;

/** خريطة حمل الأنوية: تكشف عنق الزجاجة في المعالج (مثل نواة واحدة مشبعة). */
export function CpuCores({ host, format }: Props) {
  const { t } = useTranslation();
  return (
    <section className="card detail-card" aria-labelledby="cpu-cores-title">
      <h2 id="cpu-cores-title">{t("cpu.title")}</h2>
      <div
        className="core-grid"
        dir="ltr"
        style={{ gridTemplateColumns: `repeat(${Math.max(1, host.cpu_per_core.length)}, minmax(0, 1fr))` }}
      >
        {host.cpu_per_core.map((load, index) => (
          <div
            key={index}
            className={`core ${load >= HOT_CORE_PCT ? "core-hot" : ""}`}
            title={`${t("cpu.core", { n: index })}: ${format(load)}%`}
            role="img"
            aria-label={`${t("cpu.core", { n: index })}: ${format(load)}%`}
          >
            <span style={{ blockSize: `${Math.min(100, load)}%` }} />
          </div>
        ))}
      </div>
      <p className="muted">
        {t("cpu.swap")}: <bdi>{format(host.swap_used_mb)} MB</bdi>
      </p>
    </section>
  );
}
