import { useTranslation } from "react-i18next";

import type { Lang } from "../i18n";
import type { Digits } from "../lib/format";
import { applyLanguage } from "../lib/language";
import { saveSettings } from "../lib/settings";

const LANGS: readonly Lang[] = ["ar", "en"];

interface Props {
  digits: Digits;
}

/** مبدّل اللغة: يغيّر الاتجاه فورًا ثم يحفظ الاختيار في الخلفية. */
export function LangSwitch({ digits }: Props) {
  const { t, i18n } = useTranslation();
  const active = i18n.language as Lang;

  const choose = (lang: Lang) => {
    if (lang === active) return;
    applyLanguage(lang);
    // فشل الحفظ لا يمنع التبديل؛ يبقى الاختيار فعّالًا حتى إعادة التشغيل
    void saveSettings({ lang, digits }).catch(() => undefined);
  };

  return (
    <div className="lang-switch" role="group" aria-label={t("lang.label")}>
      {LANGS.map((lang) => (
        <button
          key={lang}
          type="button"
          lang={lang}
          aria-pressed={lang === active}
          onClick={() => choose(lang)}
        >
          {t(`lang.${lang}`)}
        </button>
      ))}
    </div>
  );
}
