declare global {
  interface Window {
    pywebview?: { api: { get_token: () => Promise<string> } };
  }
}

/** مهلة انتظار جسر pywebview؛ يُحقن بعد تحميل الصفحة ويُعلن عنه بحدث pywebviewready. */
export const BRIDGE_TIMEOUT_MS = 10_000;

export class TokenUnavailableError extends Error {
  readonly code = "token_unavailable";
}

function waitForBridge(): Promise<NonNullable<Window["pywebview"]>> {
  const bridge = window.pywebview;
  if (bridge) return Promise.resolve(bridge);
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      window.removeEventListener("pywebviewready", onReady);
      reject(new TokenUnavailableError("pywebview bridge did not become ready"));
    }, BRIDGE_TIMEOUT_MS);
    function onReady() {
      clearTimeout(timer);
      if (window.pywebview) resolve(window.pywebview);
      else reject(new TokenUnavailableError("pywebviewready fired without a bridge"));
    }
    window.addEventListener("pywebviewready", onReady, { once: true });
  });
}

/** الرمز يأتي من جسر نافذة pywebview فقط، ولا يمر عبر الرابط أو التخزين المحلي. */
export async function getToken(): Promise<string> {
  const bridge = await waitForBridge();
  return bridge.api.get_token();
}
