import { useEffect, useState } from "react";

import { apiFetch } from "../lib/api";
import type { BenchProgress } from "../lib/bench";
import type { ServerSnapshot, ThermalAlert } from "../lib/control";
import { connectTelemetry, type ConnectionStatus, type Sample } from "../lib/telemetry";
import { type TuneReport, tuneStatus } from "../lib/tune";
import { getToken } from "../lib/token";

export const WINDOW_SIZE = 300;
export const LOG_CAPACITY = 2000;

export interface LiveState {
  samples: Sample[];
  latest: Sample | null;
  status: ConnectionStatus;
  server: ServerSnapshot | null;
  logs: string[];
  appLogs: string[];
  alert: ThermalAlert | null;
  bench: BenchProgress | null;
  tune: TuneReport | null;
}

const capped = <T,>(items: T[], item: T, size: number) => [...items, item].slice(-size);

/** اتصال حي واحد يغذي كل الصفحات: العيّنات، حالة الخادم، السجل، والتنبيه الحراري. */
export function useLive(): LiveState {
  const [samples, setSamples] = useState<Sample[]>([]);
  const [status, setStatus] = useState<ConnectionStatus>("connecting");
  const [server, setServer] = useState<ServerSnapshot | null>(null);
  const [logs, setLogs] = useState<string[]>([]);
  const [appLogs, setAppLogs] = useState<string[]>([]);
  const [alert, setAlert] = useState<ThermalAlert | null>(null);
  const [bench, setBench] = useState<BenchProgress | null>(null);
  const [tune, setTune] = useState<TuneReport | null>(null);

  useEffect(() => {
    let dispose: (() => void) | undefined;
    let cancelled = false;

    const onEvent = (type: string, data: unknown) => {
      if (type === "server.state") setServer(data as ServerSnapshot);
      else if (type === "server.log") setLogs((current) => capped(current, String(data), LOG_CAPACITY));
      else if (type === "app.log") setAppLogs((current) => capped(current, String(data), LOG_CAPACITY));
      else if (type === "bench.progress") setBench(data as BenchProgress);
      else if (type === "tune.report") setTune(data as TuneReport);
      else if (type === "thermal.alert") {
        const next = data as ThermalAlert;
        // عودة الحرارة للطبيعي تُخفي التنبيه
        setAlert(next.event === "recovered" ? null : next);
      }
    };

    const start = async () => {
      const token = await getToken();
      const [history, initialLogs] = await Promise.all([
        apiFetch<Sample[]>(`/api/telemetry/history?seconds=${WINDOW_SIZE}`),
        apiFetch<{ lines: string[] }>(`/api/logs?lines=${LOG_CAPACITY}`).catch(() => null),
      ]);
      if (cancelled) return;
      setSamples((current) => [...(history ?? []), ...current].slice(-WINDOW_SIZE));
      if (Array.isArray(initialLogs?.lines)) setLogs(initialLogs.lines);
      apiFetch<{ lines: string[] }>(`/api/logs?source=app&lines=${LOG_CAPACITY}`)
        .then((body) => Array.isArray(body?.lines) && setAppLogs(body.lines))
        .catch(() => undefined);
      // تقرير الضبط الأخير يبقى ظاهرًا بعد إعادة فتح النافذة
      tuneStatus()
        .then((report) => report && !Array.isArray(report) && setTune(report))
        .catch(() => undefined);
      const scheme = window.location.protocol === "https:" ? "wss" : "ws";
      dispose = connectTelemetry({
        url: `${scheme}://${window.location.host}/ws`,
        token,
        onSample: (sample) => setSamples((current) => capped(current, sample, WINDOW_SIZE)),
        onEvent,
        onStatus: setStatus,
      });
    };

    start().catch(() => setStatus("closed"));
    return () => {
      cancelled = true;
      dispose?.();
    };
  }, []);

  return { samples, latest: samples.at(-1) ?? null, status, server, logs, appLogs, alert, bench, tune };
}
