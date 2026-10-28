import { useEffect, useRef } from "react";
import uPlot from "uplot";

import { plotHeight, WINDOW_SECONDS } from "../lib/chartSize";

export interface ChartSeries {
  label: string;
  /** اسم متغير CSS للون، مثل --chart-1، حتى يتبع الوضع الداكن تلقائيًا */
  colorVar: string;
  values: (number | null)[];
  scale?: string;
}

interface Props {
  title: string;
  times: number[];
  series: ChartSeries[];
}

const formatClock = (seconds: number) =>
  new Date(seconds * 1000).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit" });

const cssVar = (name: string) =>
  getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#888";

function buildOptions(series: ChartSeries[], width: number, height: number): uPlot.Options {
  const grid = { stroke: cssVar("--chart-grid"), width: 1 };
  const axisStroke = cssVar("--text-muted");
  const scales = [...new Set(series.map((s) => s.scale ?? "y"))];
  return {
    width,
    height,
    legend: { show: true },
    cursor: { drag: { x: false, y: false } },
    // محور الزمن ثابت على آخر 5 دقائق حتى لا يتمدد لسنوات حين تكون العيّنات قليلة
    scales: { x: { time: true, range: (_u, _min, max) => [max - WINDOW_SECONDS, max] } },
    axes: [
      // الوقت فقط (ساعة:دقيقة:ثانية) حتى لا تتراكب التسمية الأولى مع التاريخ
      { stroke: axisStroke, grid, values: (_u, splits) => splits.map(formatClock) },
      ...scales.map((scale, index) => ({
        scale,
        stroke: axisStroke,
        grid: index === 0 ? grid : { show: false },
        side: index === 0 ? 3 : 1,
      })),
    ],
    series: [
      {},
      ...series.map((s) => ({
        label: s.label,
        scale: s.scale ?? "y",
        stroke: cssVar(s.colorVar),
        width: 2,
        points: { show: false },
      })),
    ],
  };
}

/**
 * رسم حي بـ uPlot. محور الزمن من اليسار إلى اليمين في اللغتين (اصطلاح الرسوم)،
 * لذلك الحاوية dir="ltr" دائمًا؛ ينعكس التخطيط المحيط فقط.
 */
export function LiveChart({ title, times, series }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const plotRef = useRef<uPlot | null>(null);
  const labels = series.map((s) => s.label).join("|");

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    const size = () => ({
      width: container.clientWidth || 600,
      height: plotHeight(container.clientHeight),
    });
    const plot = new uPlot(buildOptions(series, size().width, size().height), [[]], container);
    plotRef.current = plot;
    const resize = () => plot.setSize(size());
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(resize);
    observer?.observe(container);
    return () => {
      observer?.disconnect();
      plot.destroy();
      plotRef.current = null;
    };
    // نعيد بناء الرسم عند تغيّر أسماء السلاسل (تبديل اللغة) فقط، لا مع كل عيّنة
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [labels]);

  useEffect(() => {
    plotRef.current?.setData([times, ...series.map((s) => s.values)] as uPlot.AlignedData);
  }, [times, series]);

  return (
    <section className="card chart-card">
      <h2>{title}</h2>
      <div className="chart-canvas" dir="ltr" ref={containerRef} />
    </section>
  );
}
