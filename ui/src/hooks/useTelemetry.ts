import { useEffect, useState } from "react";

import { apiFetch } from "../lib/api";
import { connectTelemetry, type ConnectionStatus, type Sample } from "../lib/telemetry";
import { getToken } from "../lib/token";

export const WINDOW_SIZE = 300;

interface TelemetryState {
  samples: Sample[];
  latest: Sample | null;
  status: ConnectionStatus;
}

const appendCapped = (samples: Sample[], sample: Sample) =>
  [...samples, sample].slice(-WINDOW_SIZE);

/** يملأ آخر 5 دقائق من السجل ثم يتابع العيّنات الحية عبر WebSocket. */
export function useTelemetry(): TelemetryState {
  const [samples, setSamples] = useState<Sample[]>([]);
  const [status, setStatus] = useState<ConnectionStatus>("connecting");

  useEffect(() => {
    let dispose: (() => void) | undefined;
    let cancelled = false;

    const start = async () => {
      const token = await getToken();
      const history = await apiFetch<Sample[]>(`/api/telemetry/history?seconds=${WINDOW_SIZE}`);
      if (cancelled) return;
      setSamples((current) => [...(history ?? []), ...current].slice(-WINDOW_SIZE));
      const scheme = window.location.protocol === "https:" ? "wss" : "ws";
      dispose = connectTelemetry({
        url: `${scheme}://${window.location.host}/ws`,
        token,
        onSample: (sample) => setSamples((current) => appendCapped(current, sample)),
        onStatus: setStatus,
      });
    };

    start().catch(() => setStatus("closed"));
    return () => {
      cancelled = true;
      dispose?.();
    };
  }, []);

  return { samples, latest: samples.at(-1) ?? null, status };
}
