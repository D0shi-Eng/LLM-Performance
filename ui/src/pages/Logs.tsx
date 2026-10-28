import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { useFormat } from "../hooks/useFormat";
import type { Digits } from "../lib/format";

interface Props {
  lines: string[];
  digits: Digits;
}

/** السجل الحي: تمرير تلقائي يتوقف بمجرد أن يمرر المستخدم للأعلى. */
export function Logs({ lines, digits }: Props) {
  const { t } = useTranslation();
  const format = useFormat(digits);
  const [filter, setFilter] = useState("");
  const [follow, setFollow] = useState(true);
  const viewRef = useRef<HTMLPreElement>(null);

  const visible = useMemo(() => {
    const needle = filter.trim().toLowerCase();
    return needle ? lines.filter((line) => line.toLowerCase().includes(needle)) : lines;
  }, [lines, filter]);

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

  return (
    <div className="page page-logs">
      <section className="card log-card" aria-labelledby="logs-title">
        <header className="card-header">
          <h2 id="logs-title">{t("logs.title")}</h2>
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
        <pre ref={viewRef} className="log-view" dir="ltr" onScroll={onScroll} data-testid="log-view">
          {visible.length === 0 ? t("logs.empty") : visible.join("\n")}
        </pre>
      </section>
    </div>
  );
}
