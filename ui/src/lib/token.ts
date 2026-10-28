declare global {
  interface Window {
    pywebview?: { api: { get_token: () => Promise<string> } };
  }
}

export class TokenUnavailableError extends Error {
  readonly code = "token_unavailable";
}

/** الرمز يأتي من جسر نافذة pywebview فقط، ولا يمر عبر الرابط أو التخزين المحلي. */
export async function getToken(): Promise<string> {
  const api = window.pywebview?.api;
  if (!api) throw new TokenUnavailableError("pywebview bridge is not available");
  return api.get_token();
}
