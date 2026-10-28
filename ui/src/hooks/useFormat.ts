import { useCallback } from "react";
import { useTranslation } from "react-i18next";

import type { Lang } from "../i18n";
import { formatNumber } from "../lib/format";

/** دالة تنسيق مربوطة باللغة الحالية؛ الأرقام لاتينية دائمًا. */
export function useFormat() {
  const { i18n } = useTranslation();
  const lang = (i18n.language === "en" ? "en" : "ar") as Lang;
  return useCallback((value: number, fractionDigits = 0) => formatNumber(value, lang, fractionDigits), [lang]);
}
