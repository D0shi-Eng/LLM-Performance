import { useState } from "react";
import { useTranslation } from "react-i18next";

import { ConnectionBadge } from "./components/ConnectionBadge";
import { ExportCsvButton } from "./components/ExportCsvButton";
import { LangSwitch } from "./components/LangSwitch";
import { NavRail, type Page } from "./components/NavRail";
import { ThemeSwitch } from "./components/ThemeSwitch";
import { ThermalAlertBar } from "./components/ThermalAlertBar";
import { useAppSettings } from "./hooks/useAppSettings";
import { useLive } from "./hooks/useLive";
import { Chat } from "./pages/Chat";
import { Control } from "./pages/Control";
import { Games } from "./pages/Games";
import { Lab } from "./pages/Lab";
import { Library } from "./pages/Library";
import { Logs } from "./pages/Logs";
import { Models } from "./pages/Models";
import { Overview } from "./pages/Overview";
import { Settings } from "./pages/Settings";

/** الإطار العام: شريط علوي، تنقل جانبي، وصفحة تملأ باقي الشاشة. */
export function App() {
  const { t } = useTranslation();
  const { theme } = useAppSettings();
  const [page, setPage] = useState<Page>("overview");
  const live = useLive();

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
          <ThemeSwitch />
          <LangSwitch />
        </div>
      </header>
      <ThermalAlertBar alert={live.alert} />
      <div className="workspace">
        <NavRail page={page} onChange={setPage} />
        <main className="content">
          {page === "overview" ? (
            <Overview key={theme} samples={live.samples} latest={live.latest} snapshot={live.server} />
          ) : null}
          {page === "models" ? <Models snapshot={live.server} /> : null}
          {page === "lab" ? <Lab progress={live.bench} snapshot={live.server} tune={live.tune} /> : null}
          {page === "library" ? <Library /> : null}
          {page === "chat" ? <Chat /> : null}
          {page === "games" ? <Games /> : null}
          {page === "control" ? <Control /> : null}
          {page === "logs" ? (
            <Logs lines={live.logs} appLines={live.appLogs} external={live.latest?.server.ownership !== "owned"} />
          ) : null}
          {page === "settings" ? <Settings /> : null}
        </main>
      </div>
    </div>
  );
}
