import { getToken, TokenUnavailableError } from "./token";

afterEach(() => {
  delete window.pywebview;
  vi.useRealTimers();
});

test("returns token immediately when the bridge already exists", async () => {
  window.pywebview = { api: { get_token: async () => "ready-token" } };
  await expect(getToken()).resolves.toBe("ready-token");
});

test("waits for pywebviewready when the bridge is injected late", async () => {
  const pending = getToken();
  window.pywebview = { api: { get_token: async () => "late-token" } };
  window.dispatchEvent(new Event("pywebviewready"));
  await expect(pending).resolves.toBe("late-token");
});

test("rejects when the bridge never arrives", async () => {
  vi.useFakeTimers();
  const pending = getToken();
  const assertion = expect(pending).rejects.toBeInstanceOf(TokenUnavailableError);
  await vi.advanceTimersByTimeAsync(10_000);
  await assertion;
});
