import { useMemo } from "react";
import { useTranslation } from "react-i18next";

import { AdvisorPanel } from "../components/AdvisorPanel";
import { BottleneckBanner } from "../components/BottleneckBanner";
import { CpuCores } from "../components/CpuCores";
import { DiscoveryPanel } from "../components/DiscoveryPanel";
import { GpuDetails } from "../components/GpuDetails";
import { KpiTile, type Tone } from "../components/KpiTile";
import { LiveChart } from "../components/LiveChart";
import { ServerCard } from "../components/ServerCard";
import { ServerControls } from "../components/ServerControls";
import { useFormat } from "../hooks/useFormat";
import { recentBottleneck } from "../lib/bottleneck";
import type { ServerSnapshot } from "../lib/control";
import type { Digits } from "../lib/format";
import type { Sample } from "../lib/telemetry";

interface Props {
  samples: Sample[];
  latest: Sample | null;
  digits: Digits;
  snapshot?: ServerSnapshot | null;
}

const WARN_TEMP_C = 75;
const STOP_TEMP_C = 80;
const MB_PER_GB = 1024;

function temperatureTone(temp: number): Tone {
  if (temp >= STOP_TEMP_C) return "danger";
  if (temp >= WARN_TEMP_C) return "warn";
  return "neutral";
}

/** أثناء التوليد: السرعة الحية؛ وفي الخمول: متوسط آخر طلب بدل صفر يبدو كعطل. */
function generationTile(server: Sample["server"], t: (key: string) => string) {
  if (server.status !== "ready") return { value: server.gen_tok_s, detail: undefined };
  if ((server.slots_busy ?? 0) > 0) return { value: server.gen_tok_s, detail: t("kpi.generating") };
  const last = server.last_gen_tok_s ?? null;
  return { value: last ?? 0, detail: last === null ? t("kpi.idle_none") : t("kpi.idle_last") };
}

/** صفحة النظرة العامة: مربعات الأرقام والرسوم الحية وبطاقة الخادم. */
export function Overview({ samples, latest, digits, snapshot = null }: Props) {
  const { t } = useTranslation();
  const format = useFormat(digits);

  const chartData = useMemo(
    () => ({
      times: samples.map((s) => s.t),
      generation: samples.map((s) => s.server.gen_tok_s),
      temperature: samples.map((s) => s.gpu?.temp_c ?? null),
      power: samples.map((s) => s.gpu?.power_w ?? null),
    }),
    [samples],
  );

  if (!latest) return null;
  const { gpu, host, server } = latest;
  const gb = (mb: number) => format(mb / MB_PER_GB, 1);
  const generation = generationTile(server, t);
  const ofTotal = (used: string, total: string) => `${used} ${t("kpi.of")} ${total}`;

  return (
    <div className="page page-overview">
      <BottleneckBanner
        bottleneck={recentBottleneck(samples)}
        powerLimitW={gpu?.power_limit_w ?? null}
        format={format}
      />

      <div className="kpi-grid">
        <KpiTile
          id="gen_tok_s"
          label={t("kpi.gen_tok_s")}
          value={generation.value === null ? null : format(generation.value, 1)}
          unit={t("units.tok_s")}
          detail={generation.detail}
        />
        <KpiTile
          id="vram"
          label={t("kpi.vram")}
          value={gpu ? gb(gpu.vram_used_mb) : null}
          unit={t("units.gb")}
          detail={gpu ? ofTotal(gb(gpu.vram_used_mb), gb(gpu.vram_total_mb)) : undefined}
        />
        <KpiTile
          id="gpu_temp"
          label={t("kpi.gpu_temp")}
          value={gpu ? format(gpu.temp_c) : null}
          unit={t("units.celsius")}
          tone={gpu ? temperatureTone(gpu.temp_c) : "neutral"}
        />
        <KpiTile
          id="power"
          label={t("kpi.power")}
          value={gpu ? format(gpu.power_w) : null}
          unit={t("units.watt")}
          detail={gpu ? ofTotal(format(gpu.power_w), format(gpu.power_limit_w)) : undefined}
        />
        <KpiTile
          id="cpu"
          label={t("kpi.cpu")}
          value={format(host.cpu_pct, 1)}
          unit={t("units.percent")}
        />
        <KpiTile
          id="ram"
          label={t("kpi.ram")}
          value={gb(host.ram_used_mb)}
          unit={t("units.gb")}
          detail={ofTotal(gb(host.ram_used_mb), gb(host.ram_total_mb))}
        />
      </div>

      <AdvisorPanel />

      <div className="chart-grid">
        <LiveChart
          title={t("chart.generation")}
          times={chartData.times}
          series={[{ label: t("units.tok_s"), colorVar: "--chart-1", values: chartData.generation }]}
        />
        <LiveChart
          title={t("chart.thermal")}
          times={chartData.times}
          series={[
            { label: t("chart.temp_series"), colorVar: "--chart-2", values: chartData.temperature, scale: "temp" },
            { label: t("chart.power_series"), colorVar: "--chart-1", values: chartData.power, scale: "power" },
          ]}
        />
      </div>

      <div className="bottom-grid">
        <ServerCard server={server} format={format}>
          <ServerControls snapshot={snapshot} />
        </ServerCard>
        <DiscoveryPanel />
        <GpuDetails gpu={gpu} format={format} />
        <CpuCores host={host} format={format} />
      </div>
    </div>
  );
}
