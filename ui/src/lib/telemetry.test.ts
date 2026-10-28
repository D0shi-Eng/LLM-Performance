import { act, renderHook, waitFor } from "@testing-library/react";

import { useLive } from "../hooks/useLive";
import { connectTelemetry, type Sample } from "./telemetry";

class FakeWebSocket {
  static instances: FakeWebSocket[] = [];
  sent: string[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: ((event: { code: number }) => void) | null = null;
  closed = false;

  constructor(readonly url: string) {
    FakeWebSocket.instances.push(this);
  }
  send(data: string) {
    this.sent.push(data);
  }
  close() {
    this.closed = true;
  }
  open() {
    this.onopen?.();
  }
  message(payload: unknown) {
    this.onmessage?.({ data: JSON.stringify(payload) });
  }
  drop(code = 1006) {
    this.onclose?.({ code });
  }
}

const sample = (t: number) => ({ t }) as unknown as Sample;
const latest = () => FakeWebSocket.instances.at(-1)!;

function connect(onSample = vi.fn(), onStatus = vi.fn()) {
  const dispose = connectTelemetry({
    url: "ws://127.0.0.1:1/ws",
    token: "secret",
    onSample,
    onStatus,
    WebSocketImpl: FakeWebSocket as unknown as typeof WebSocket,
  });
  return { dispose, onSample, onStatus };
}

beforeEach(() => {
  FakeWebSocket.instances = [];
  vi.useFakeTimers();
});

afterEach(() => vi.useRealTimers());

test("sends auth on open", () => {
  connect();
  latest().open();
  expect(JSON.parse(latest().sent[0])).toEqual({ type: "auth", token: "secret" });
});

test("delivers samples and reports open after auth.ok", () => {
  const { onSample, onStatus } = connect();
  latest().open();
  latest().message({ type: "auth.ok" });
  latest().message({ type: "telemetry.sample", data: sample(7) });
  expect(onStatus).toHaveBeenLastCalledWith("open");
  expect(onSample).toHaveBeenCalledWith(sample(7));
});

test("reconnects with backoff 1,2,4,8,8 seconds", () => {
  connect();
  const delays = [1000, 2000, 4000, 8000, 8000];
  for (const delay of delays) {
    const before = FakeWebSocket.instances.length;
    latest().drop();
    vi.advanceTimersByTime(delay - 1);
    expect(FakeWebSocket.instances.length).toBe(before);
    vi.advanceTimersByTime(1);
    expect(FakeWebSocket.instances.length).toBe(before + 1);
  }
});

test("does not reconnect after 4401", () => {
  const { onStatus } = connect();
  latest().drop(4401);
  vi.advanceTimersByTime(60_000);
  expect(FakeWebSocket.instances.length).toBe(1);
  expect(onStatus).toHaveBeenLastCalledWith("closed");
});

test("dispose stops reconnecting", () => {
  const { dispose } = connect();
  dispose();
  latest().drop();
  vi.advanceTimersByTime(60_000);
  expect(FakeWebSocket.instances.length).toBe(1);
});

test("keeps only last 300 samples", async () => {
  vi.useRealTimers();
  window.pywebview = { api: { get_token: async () => "secret" } };
  vi.stubGlobal("fetch", vi.fn(async () => new Response("[]")));
  vi.stubGlobal("WebSocket", FakeWebSocket);
  const { result } = renderHook(() => useLive());
  await waitFor(() => expect(FakeWebSocket.instances.length).toBe(1));
  act(() => {
    latest().open();
    latest().message({ type: "auth.ok" });
    for (let t = 0; t < 305; t += 1) latest().message({ type: "telemetry.sample", data: sample(t) });
  });
  expect(result.current.samples).toHaveLength(300);
  expect(result.current.samples[0].t).toBe(5);
  expect(result.current.latest?.t).toBe(304);
  expect(result.current.status).toBe("open");
});

test("routes server state, logs and thermal alerts", async () => {
  vi.useRealTimers();
  window.pywebview = { api: { get_token: async () => "secret" } };
  vi.stubGlobal("fetch", vi.fn(async () => new Response("[]")));
  vi.stubGlobal("WebSocket", FakeWebSocket);
  const { result } = renderHook(() => useLive());
  await waitFor(() => expect(FakeWebSocket.instances.length).toBe(1));
  act(() => {
    latest().open();
    latest().message({ type: "server.state", data: { state: "loading" } });
    latest().message({ type: "server.log", data: "load_tensors: done" });
    latest().message({ type: "thermal.alert", data: { event: "warn", temp_c: 76 } });
  });
  expect(result.current.server?.state).toBe("loading");
  expect(result.current.logs).toEqual(["load_tensors: done"]);
  expect(result.current.alert).toEqual({ event: "warn", temp_c: 76 });
  act(() => latest().message({ type: "thermal.alert", data: { event: "recovered", temp_c: 60 } }));
  expect(result.current.alert).toBeNull();
});
