import { useState } from "react";
import { useTranslation } from "react-i18next";

import { NumberField } from "../components/NumberField";
import { useFormat } from "../hooks/useFormat";
import { type ChatMessage, type ChatStats, streamChat } from "../lib/chat";
import { errorOf } from "../lib/control";
import "../styles/chat.css";

/** محادثة مع النموذج المراقَب الآن، بسرعة التوليد وزمن أول توكن لكل رد. */
export function Chat() {
  const { t } = useTranslation();
  const format = useFormat();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [temperature, setTemperature] = useState(0.7);
  const [maxTokens, setMaxTokens] = useState(1024);
  const [stats, setStats] = useState<ChatStats | null>(null);
  const [problem, setProblem] = useState<{ key: string; params: Record<string, unknown> } | null>(null);
  // وجود متحكم إيقاف = رد يُبث الآن
  const [controller, setController] = useState<AbortController | null>(null);
  const streaming = controller !== null;

  const send = async () => {
    const text = draft.trim();
    if (!text || streaming) return;
    const history: ChatMessage[] = [...messages, { role: "user", content: text }];
    setMessages([...history, { role: "assistant", content: "" }]);
    setDraft("");
    setStats(null);
    setProblem(null);
    const current = new AbortController();
    setController(current);
    try {
      await streamChat(
        history,
        { temperature, max_tokens: maxTokens },
        (event) => {
          if (event.type === "delta") {
            // الرد يُبنى تدريجيًا في آخر رسالة
            setMessages((current) => {
              const last = current[current.length - 1];
              return [...current.slice(0, -1), { ...last, content: last.content + event.text }];
            });
          } else if (event.type === "done") {
            setStats(event);
          } else {
            setProblem({ key: `codes.${event.code.replace(/\./g, "_")}`, params: event.params });
          }
        },
        current.signal,
      );
    } catch (error) {
      if (!current.signal.aborted) setProblem(errorOf(error));
    } finally {
      setController(null);
    }
  };

  return (
    <div className="page page-chat">
      <section className="card chat-card" aria-labelledby="chat-title">
        <header className="card-header">
          <h2 id="chat-title">{t("chat.title")}</h2>
          {stats ? (
            <span className="pill pill-ready" role="status">
              {t("chat.stats", {
                tps: stats.tok_s === null ? "—" : format(stats.tok_s, 1),
                ttft: stats.ttft_ms === null ? "—" : format(stats.ttft_ms),
                tokens: stats.tokens,
              })}
            </span>
          ) : null}
        </header>
        <ol className="chat-log" aria-live="polite">
          {messages.length === 0 ? <li className="muted">{t("chat.empty")}</li> : null}
          {messages.map((message, index) => (
            <li key={index} className={`chat-message chat-${message.role}`}>
              <span className="chat-role">{t(`chat.roles.${message.role}`)}</span>
              <p dir="auto">{message.content || (streaming ? "…" : "")}</p>
            </li>
          ))}
        </ol>
        {problem ? (
          <p className="alert alert-error" role="alert">
            {t(problem.key, problem.params)}
          </p>
        ) : null}
        <form
          className="chat-composer"
          onSubmit={(event) => {
            event.preventDefault();
            void send();
          }}
        >
          <textarea
            dir="auto"
            rows={3}
            value={draft}
            placeholder={t("chat.placeholder")}
            aria-label={t("chat.placeholder")}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={(event) => {
              // Enter يرسل، وShift+Enter سطر جديد
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                void send();
              }
            }}
          />
          <div className="actions">
            {streaming ? (
              <button type="button" className="button-danger" onClick={() => controller?.abort()}>
                {t("chat.stop")}
              </button>
            ) : (
              <button type="submit" className="button-primary" disabled={!draft.trim()}>
                {t("chat.send")}
              </button>
            )}
            <button
              type="button"
              className="button-secondary"
              disabled={streaming || messages.length === 0}
              onClick={() => {
                setMessages([]);
                setStats(null);
              }}
            >
              {t("chat.clear")}
            </button>
          </div>
        </form>
        <div className="field-grid">
          <NumberField
            label={t("chat.max_tokens")}
            value={maxTokens}
            min={1}
            max={8192}
            onChange={(value) => setMaxTokens(value ?? 1024)}
          />
          <label className="field">
            <span>{t("chat.temperature", { value: temperature.toFixed(1) })}</span>
            <input
              type="range"
              min={0}
              max={2}
              step={0.1}
              value={temperature}
              onChange={(event) => setTemperature(Number(event.target.value))}
            />
          </label>
        </div>
      </section>
    </div>
  );
}
