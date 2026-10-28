import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { useFormat } from "../hooks/useFormat";

type Source = "server" | "app";

interface Props {
  /** مخرجات الخادم الذي شغّلته الأداة */
  lines: string[];
  /** أحداث الأداة نفسها؛ متاحة دائمًا */
  appLines: string[];
  /** الخادم المراقَب شُغّل خارج الأداة، فلا يمكن قراءة مخرجاته */
  external: boolean;
}

/** السجل الحي بتبويبين؛ التمرير التلقائي يتوقف بمجرد أن يمرر المستخدم للأعلى. */
export function Logs({ lines, appLines, external }: Props) {
  const { t } = useTranslation();
  const format = useFormat();
  const [source, setSource] = useState<Source>("server");
  const [filter, setFilter] = useState("");
  const [follow, setFollow] = useState(true);
  const viewRef = useRef<HTMLPreElement>(null);
  const current = source === "server" ? lines : appLines;

  const visible = useMemo(() => {
    const needle = filter.trim().toLowerCase();
    return needle ? current.filter((line) => line.toLowerCase().includes(needle)) : current;
  }, [current, filter]);

  useEffect(() => {
    const view = viewRef.current;
    if (follow && view) view.scrollTop = view.scrollHeight;
  }, [visible, follow]);

  const onScroll = () => {
    const view = viewRef.current;
    if (!view) return;
    const atBottom = view.scrollHeight - view.scrollTop - view.clientHeight < 24;
    if (atBottom !== follow) setFollow(atBottom);
  };

  const empty = source === "server" ? t("logs.empty") : t("logs.app_empty");

  return (
    <div className="page page-logs">
      <section className="card log-card" aria-labelledby="logs-title">
        <header className="card-header">
          <h2 id="logs-title">{t("logs.title")}</h2>
          <div className="segmented" role="tablist">
            {(["server", "app"] as const).map((item) => (
              <button
                key={item}
                type="button"
                role="tab"
                aria-selected={item === source}
                onClick={() => setSource(item)}
              >
                {t(item === "server" ? "logs.tab_server" : "logs.tab_app")}
              </button>
            ))}
          </div>
          <div className="toolbar">
            <span className="muted">{t("logs.count", { n: format(visible.length) })}</span>
            <input
              type="search"
              className="search"
              placeholder={t("logs.filter")}
              value={filter}
              onChange={(event) => setFilter(event.target.value)}
            />
            <button type="button" className="button-secondary" onClick={() => setFollow((value) => !value)}>
              {follow ? t("logs.pause") : t("logs.resume")}
            </button>
          </div>
        </header>
        {source === "server" && external && lines.length === 0 ? (
          <p className="alert alert-info" role="note">
            {t("logs.external_note")}
          </p>
        ) : null}
        <pre ref={viewRef} className="log-view" dir="ltr" onScroll={onScroll} data-testid="log-view">
          {visible.length === 0 ? empty : visible.join("\n")}
        </pre>
      </section>
    </div>
  );
}
