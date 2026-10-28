import { useTranslation } from "react-i18next";

import type { ConnectionStatus } from "../lib/telemetry";

/** مؤشر حالة الاتصال الحي بالخلفية. */
export function ConnectionBadge({ status }: { status: ConnectionStatus }) {
  const { t } = useTranslation();
  return (
    <span className={`connection connection-${status}`} aria-live="polite">
      <span className="dot" aria-hidden="true" />
      {t(`connection.${status}`)}
    </span>
  );
}
