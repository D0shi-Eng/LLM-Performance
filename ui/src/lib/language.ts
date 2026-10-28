import i18next from "i18next";

import type { Lang } from "../i18n";

/** يطبّق اللغة على الترجمة وعلى اتجاه الصفحة كاملًا (rtl/ltr). */
export function applyLanguage(lang: Lang): void {
  void i18next.changeLanguage(lang);
  const root = document.documentElement;
  root.lang = lang;
  root.dir = lang === "ar" ? "rtl" : "ltr";
}
