import { ApiError, TOKEN_HEADER } from "./api";
import { getToken } from "./token";

export interface ChatMessage {
  role: "system" | "user" | "assistant";
  content: string;
}

export interface ChatStats {
  tokens: number;
  tok_s: number | null;
  ttft_ms: number | null;
  prompt_tok_s: number | null;
}

export type ChatEvent =
  | { type: "delta"; text: string }
  | ({ type: "done" } & ChatStats)
  | { type: "error"; code: string; params: Record<string, unknown> };

export interface ChatOptions {
  temperature: number;
  max_tokens: number;
}

/** يبث رد النموذج حدثًا حدثًا (NDJSON)؛ الإيقاف عبر AbortSignal يقطع الاتصال فيتوقف الخادم. */
export async function streamChat(
  messages: ChatMessage[],
  options: ChatOptions,
  onEvent: (event: ChatEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json", [TOKEN_HEADER]: await getToken() },
    body: JSON.stringify({ messages, ...options }),
    signal,
  });
  if (!response.ok || !response.body) {
    const body = await response.json().catch(() => null);
    throw new ApiError(body?.error?.code ?? "network", response.status, body?.error?.params ?? {});
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    // السطر الأخير قد يكون ناقصًا؛ يبقى في المخزن حتى يكتمل
    buffer = lines.pop() ?? "";
    for (const line of lines) {
      if (line.trim()) onEvent(JSON.parse(line) as ChatEvent);
    }
  }
}
