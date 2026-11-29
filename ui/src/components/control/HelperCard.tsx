import { useTranslation } from "react-i18next";

import type { HelperStatus } from "../../lib/tweaks";

interface Props {
  helper: HelperStatus | null;
  busy: boolean;
  onEnable: () => void;
  onDisable: () => void;
  onCheck: () => void;
}

/** بطاقة التحكم العميق: حالة المساعد بصلاحيات المدير وزر تفعيله بموافقة المستخدم. */
export function HelperCard({ helper, busy, onEnable, onDisable, onCheck }: Props) {
  const { t } = useTranslation();
  const state = !helper?.installed ? "off" : helper.running ? "on" : "starting";

  return (
    <section className="card helper-card" aria-labelledby="helper-title">
      <header className="card-header">
        <h2 id="helper-title">{t("center.helper.title")}</h2>
        <span className={`pill pill-helper-${state}`} role="status">
          {t(`center.helper.state_${state}`)}
        </span>
      </header>
      <p className="muted">{t("center.helper.explain")}</p>
      <div className="actions">
        {state === "off" ? (
          <button type="button" className="button-primary" disabled={busy} onClick={onEnable}>
            {t("center.helper.enable")}
          </button>
        ) : (
          <button type="button" className="button-secondary" disabled={busy} onClick={onDisable}>
            {t("center.helper.disable")}
          </button>
        )}
        <button type="button" className="button-secondary" disabled={busy} onClick={onCheck}>
          {t("center.helper.check")}
        </button>
      </div>
      <p className="alert alert-info">{t("center.helper.protected_note")}</p>
    </section>
  );
}
