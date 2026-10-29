import { type ChatEvent, streamChat } from "./chat";

beforeEach(() => {
  window.pywebview = { api: { get_token: async () => "t" } };
});

function streamOf(chunks: string[]): Response {
  const encoder = new TextEncoder();
  const body = new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
      controller.close();
    },
  });
  return new Response(body, { headers: { "Content-Type": "application/x-ndjson" } });
}

test("events split across chunks are reassembled", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () =>
      streamOf([
        '{"type":"delta","te',
        'xt":"مر"}\n{"type":"delta","text":"حبا"}\n',
        '{"type":"done","tokens":2,"tok_s":40,"ttft_ms":90,"prompt_tok_s":null}\n',
      ]),
    ),
  );
  const events: ChatEvent[] = [];
  await streamChat(
    [{ role: "user", content: "x" }],
    { temperature: 0.7, max_tokens: 64 },
    (e) => events.push(e),
    new AbortController().signal,
  );
  expect(events.map((e) => e.type)).toEqual(["delta", "delta", "done"]);
  expect(events[0]).toEqual({ type: "delta", text: "مر" });
});

test("a rejected request surfaces its error code", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(
      async () =>
        new Response(JSON.stringify({ error: { code: "chat.invalid_messages", params: {} } }), { status: 422 }),
    ),
  );
  await expect(
    streamChat([], { temperature: 0.7, max_tokens: 64 }, () => undefined, new AbortController().signal),
  ).rejects.toMatchObject({ code: "chat.invalid_messages" });
});
