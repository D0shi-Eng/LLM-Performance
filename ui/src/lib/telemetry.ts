/** أنواع العيّنة مطابقة حرفيًا لـ sample_to_dict في الخلفية (snake_case). */
export type ThrottleReason =
  | "gpu_idle"
  | "app_clocks"
  | "sw_power_cap"
  | "hw_slowdown"
  | "sync_boost"
  | "sw_thermal"
  | "hw_thermal"
  | "hw_power_brake";

export interface Gpu {
  name: string;
  util_pct: number;
  vram_used_mb: number;
  vram_total_mb: number;
  temp_c: number;
  power_w: number;
  power_limit_w: number;
  clock_gr_mhz: number;
  clock_mem_mhz: number;
  fan_pct: number | null;
  throttle: ThrottleReason[];
  bottleneck: Exclude<ThrottleReason, "gpu_idle"> | null;
}

export interface Host {
  cpu_pct: number;
  cpu_per_core: number[];
  ram_used_mb: number;
  ram_total_mb: number;
  swap_used_mb: number;
}

export type ServerStatus = "down" | "loading" | "ready" | "error";

export interface Server {
  status: ServerStatus;
  ownership: "external" | "owned";
  base_url: string;
  build: string | null;
  model_alias: string | null;
  n_ctx: number | null;
  slots_busy: number | null;
  gen_tok_s: number | null;
  prompt_tok_s_avg: number | null;
  n_tokens_max: number | null;
  metrics_enabled: boolean;
  last_gen_tok_s?: number | null;
}

export interface Sample {
  t: number;
  gpu: Gpu | null;
  host: Host;
  server: Server;
}

export type ConnectionStatus = "connecting" | "open" | "closed";

interface ConnectOptions {
  url: string;
  token: string;
  onSample: (sample: Sample) => void;
  /** باقي الأحداث الحية: server.state و server.log و thermal.alert */
  onEvent?: (type: string, data: unknown) => void;
  onStatus: (status: ConnectionStatus) => void;
  WebSocketImpl?: typeof WebSocket;
}

const BACKOFF_MS = [1000, 2000, 4000, 8000] as const;
const CLOSE_UNAUTHORIZED = 4401;

/**
 * اتصال حي بالخلفية مع إعادة اتصال متدرجة.
 * رفض الرمز (4401) نهائي؛ لا جدوى من إعادة المحاولة بنفس الرمز.
 */
export function connectTelemetry({
  url,
  token,
  onSample,
  onEvent,
  onStatus,
  WebSocketImpl = WebSocket,
}: ConnectOptions): () => void {
  let attempt = 0;
  let disposed = false;
  let socket: WebSocket | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;

  const open = () => {
    onStatus("connecting");
    socket = new WebSocketImpl(url);
    socket.onopen = () => socket?.send(JSON.stringify({ type: "auth", token }));
    socket.onmessage = (event) => {
      const message = JSON.parse(String(event.data));
      if (message.type === "auth.ok") {
        attempt = 0;
        onStatus("open");
      } else if (message.type === "telemetry.sample") {
        onSample(message.data as Sample);
      } else if (typeof message.type === "string") {
        onEvent?.(message.type, message.data);
      }
    };
    socket.onclose = (event) => {
      if (disposed) return;
      if (event.code === CLOSE_UNAUTHORIZED) {
        onStatus("closed");
        return;
      }
      onStatus("connecting");
      const delay = BACKOFF_MS[Math.min(attempt, BACKOFF_MS.length - 1)];
      attempt += 1;
      timer = setTimeout(open, delay);
    };
  };

  open();
  return () => {
    disposed = true;
    clearTimeout(timer);
    socket?.close();
  };
}
