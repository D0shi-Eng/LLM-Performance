import { useTranslation } from "react-i18next";

import { useAppSettings } from "../hooks/useAppSettings";
import type { Lang } from "../i18n";

const LANGS: readonly Lang[] = ["ar", "en"];

/** مبدّل اللغة في الشريط العلوي؛ يقرأ ويكتب المصدر المشترك نفسه الذي تستخدمه صفحة الإعدادات. */
export function LangSwitch() {
  const { t } = useTranslation();
  const { lang: active, setLang } = useAppSettings();

  return (
    <div className="lang-switch" role="group" aria-label={t("lang.label")}>
      {LANGS.map((lang) => (
        <button
          key={lang}
          type="button"
          lang={lang}
          aria-pressed={lang === active}
          onClick={() => lang !== active && setLang(lang)}
        >
          {t(`lang.${lang}`)}
        </button>
      ))}
    </div>
  );
}
