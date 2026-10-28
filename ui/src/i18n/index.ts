import i18next from "i18next";
import { initReactI18next } from "react-i18next";

import ar from "./ar.json";
import en from "./en.json";

export type Lang = "ar" | "en";

/** يهيّئ الترجمة مرة واحدة؛ الاستدعاءات اللاحقة تغيّر اللغة فقط. */
export async function initI18n(lang: Lang): Promise<void> {
  if (i18next.isInitialized) {
    await i18next.changeLanguage(lang);
    return;
  }
  await i18next.use(initReactI18next).init({
    lng: lang,
    fallbackLng: "en",
    resources: { ar: { translation: ar }, en: { translation: en } },
    interpolation: { escapeValue: false },
  });
}

export default i18next;
