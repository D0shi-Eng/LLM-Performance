import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { ConnectionBadge } from "./components/ConnectionBadge";
import { ExportCsvButton } from "./components/ExportCsvButton";
import { LangSwitch } from "./components/LangSwitch";
import { NavRail, type Page } from "./components/NavRail";
import { ThemeSwitch } from "./components/ThemeSwitch";
import { ThermalAlertBar } from "./components/ThermalAlertBar";
import { useLive } from "./hooks/useLive";
import type { Digits } from "./lib/format";
import { applyLanguage } from "./lib/language";
import { loadSettings } from "./lib/settings";
import { applyTheme, type Theme } from "./lib/theme";
import { Lab } from "./pages/Lab";
import { Logs } from "./pages/Logs";
import { Models } from "./pages/Models";
import { Overview } from "./pages/Overview";
import { Settings } from "./pages/Settings";

/** الإطار العام: شريط علوي، تنقل جانبي، وصفحة تملأ باقي الشاشة. */
export function App() {
  const { t } = useTranslation();
  const [digits, setDigits] = useState<Digits>("latn");
  const [page, setPage] = useState<Page>("overview");
  const [theme, setTheme] = useState<Theme>("system");
  const live = useLive();

  useEffect(() => {
    loadSettings()
      .then((settings) => {
        applyLanguage(settings.lang);
        setDigits(settings.digits);
        const saved = settings.theme ?? "system";
        applyTheme(saved);
        setTheme(saved);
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
          <ConnectionBadge status={live.status} />
          <ExportCsvButton />
          <ThemeSwitch theme={theme} onChange={setTheme} />
          <LangSwitch digits={digits} />
        </div>
      </header>
      <ThermalAlertBar alert={live.alert} />
      <div className="workspace">
        <NavRail page={page} onChange={setPage} />
        <main className="content">
          {page === "overview" ? (
            <Overview
              key={theme}
              samples={live.samples}
              latest={live.latest}
              digits={digits}
              snapshot={live.server}
            />
          ) : null}
          {page === "models" ? <Models digits={digits} snapshot={live.server} /> : null}
          {page === "lab" ? <Lab digits={digits} progress={live.bench} snapshot={live.server} tune={live.tune} /> : null}
          {page === "logs" ? <Logs lines={live.logs} digits={digits} /> : null}
          {page === "settings" ? <Settings onDigits={setDigits} /> : null}
        </main>
      </div>
    </div>
  );
}
