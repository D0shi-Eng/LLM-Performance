import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { LangSwitch } from "./components/LangSwitch";
import type { Digits } from "./lib/format";
import { applyLanguage } from "./lib/language";
import { loadSettings } from "./lib/settings";

/** الإطار العام: شريط علوي ثابت ومحتوى الصفحة. */
export function App() {
  const { t } = useTranslation();
  const [digits, setDigits] = useState<Digits>("latn");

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
        <LangSwitch digits={digits} />
      </header>
      <main className="content" />
    </div>
  );
}
