import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { ConnectionBadge } from "./components/ConnectionBadge";
import { ExportCsvButton } from "./components/ExportCsvButton";
import { LangSwitch } from "./components/LangSwitch";
import { useTelemetry } from "./hooks/useTelemetry";
import type { Digits } from "./lib/format";
import { applyLanguage } from "./lib/language";
import { loadSettings } from "./lib/settings";
import { Overview } from "./pages/Overview";

/** الإطار العام: شريط علوي ثابت وصفحة النظرة العامة. */
export function App() {
  const { t } = useTranslation();
  const [digits, setDigits] = useState<Digits>("latn");
  const { samples, latest, status } = useTelemetry();

  useEffect(() => {
    loadSettings()
      .then((settings) => {
        applyLanguage(settings.lang);
        setDigits(settings.digits);
      })
      .catch(() => undefined);
  }, []);

  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          <h1>{t("app.title")}</h1>
          <p>{t("app.subtitle")}</p>
        </div>
        <div className="topbar-actions">
          <ConnectionBadge status={status} />
          <ExportCsvButton />
          <LangSwitch digits={digits} />
        </div>
      </header>
      <main className="content">
        <Overview samples={samples} latest={latest} digits={digits} />
      </main>
    </div>
  );
}
