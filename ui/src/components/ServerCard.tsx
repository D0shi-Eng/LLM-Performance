import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import type { Server } from "../lib/telemetry";
import { Unavailable } from "./Unavailable";

interface Props {
  server: Server;
  format: (value: number, fractionDigits?: number) => string;
  /** أدوات التحكم تُعرض أسفل رأس البطاقة */
  children?: ReactNode;
}

/** نص تقني (مسار، نسخة، اسم نموذج) معزول بالاتجاه LTR داخل الجمل العربية. */
function Technical({ value }: { value: string | null }) {
  return value ? (
    <bdi dir="ltr" className="ltr">
      {value}
    </bdi>
  ) : (
    <Unavailable />
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="server-row">
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

/** بطاقة الخادم: الحالة والملكية والهوية التقنية. */
export function ServerCard({ server, format, children }: Props) {
  const { t } = useTranslation();
  const number = (value: number | null) => (value === null ? <Unavailable /> : format(value));

  return (
    <section className="card server-card" aria-labelledby="server-title">
      <header className="card-header">
        <h2 id="server-title">{t("server.title")}</h2>
        <div className="badges">
          <span className={`pill pill-${server.status}`}>{t(`server.status.${server.status}`)}</span>
          <span className="pill pill-muted">{t(`server.ownership.${server.ownership}`)}</span>
        </div>
      </header>
      {children}
      <dl className="server-grid">
        <Row label={t("server.address")}>
          <Technical value={server.base_url} />
        </Row>
        <Row label={t("server.model")}>
          <Technical value={server.model_alias} />
        </Row>
        <Row label={t("server.build")}>
          <Technical value={server.build} />
        </Row>
        <Row label={t("server.context")}>{number(server.n_ctx)}</Row>
        <Row label={t("server.peak_context")}>{number(server.n_tokens_max)}</Row>
        <Row label={t("server.busy_slots")}>{number(server.slots_busy)}</Row>
      </dl>
      {server.status === "ready" && !server.metrics_enabled ? (
        <p className="note">{t("server.metrics_disabled")}</p>
      ) : null}
    </section>
  );
}
