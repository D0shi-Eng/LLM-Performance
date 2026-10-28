import { getToken } from "./token";

export const TOKEN_HEADER = "X-LLMPerf-Token";

export class ApiError extends Error {
  constructor(
    readonly code: string,
    readonly status: number,
    readonly params: Record<string, unknown> = {},
  ) {
    super(code);
  }
}

/** طلب JSON إلى الخلفية مع رمز الجلسة؛ الأخطاء تُرجع رمزًا قابلًا للترجمة. */
export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = await getToken();
  const response = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", [TOKEN_HEADER]: token },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const error = body?.error;
    throw new ApiError(error?.code ?? "network", response.status, error?.params ?? {});
  }
  return (response.status === 204 ? null : await response.json()) as T;
}
