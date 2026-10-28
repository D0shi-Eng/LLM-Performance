import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";

import type { Lang } from "../i18n";
import { apiFetch } from "../lib/api";
import { applyLanguage } from "../lib/language";
import { applyTheme, type Theme } from "../lib/theme";

interface AppSettings {
  lang: Lang;
  theme: Theme;
  setLang: (lang: Lang) => void;
  setTheme: (theme: Theme) => void;
}

const AppSettingsContext = createContext<AppSettings | null>(null);

/** يرسل الحقل المتغير وحده؛ الخلفية تدمجه مع الباقي فلا يُكتب فوق إعداد آخر بقيمة قديمة. */
const persist = (patch: Partial<{ lang: Lang; theme: Theme }>) =>
  apiFetch("/api/settings", { method: "PUT", body: JSON.stringify(patch) }).catch(() => undefined);

/**
 * المصدر الوحيد للغة والمظهر في التطبيق كله: الشريط العلوي وصفحة الإعدادات يقرآن
 * ويكتبان هنا، فيبقيان متطابقين، ويُطبَّق التغيير فورًا أينما حدث.
 */
export function AppSettingsProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>("ar");
  const [theme, setThemeState] = useState<Theme>("system");

  useEffect(() => {
    apiFetch<{ lang?: Lang; theme?: Theme }>("/api/settings")
      .then((saved) => {
        const savedLang = saved?.lang === "en" ? "en" : "ar";
        const savedTheme = saved?.theme ?? "system";
        applyLanguage(savedLang);
        applyTheme(savedTheme);
        setLangState(savedLang);
        setThemeState(savedTheme);
      })
      .catch(() => undefined);
  }, []);

  const setLang = useCallback((next: Lang) => {
    applyLanguage(next);
    setLangState(next);
    void persist({ lang: next });
  }, []);

  const setTheme = useCallback((next: Theme) => {
    applyTheme(next);
    setThemeState(next);
    void persist({ theme: next });
  }, []);

  const value = useMemo(() => ({ lang, theme, setLang, setTheme }), [lang, theme, setLang, setTheme]);
  return <AppSettingsContext.Provider value={value}>{children}</AppSettingsContext.Provider>;
}

export function useAppSettings(): AppSettings {
  const context = useContext(AppSettingsContext);
  if (!context) throw new Error("useAppSettings must be used inside AppSettingsProvider");
  return context;
}
