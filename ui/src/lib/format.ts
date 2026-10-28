import type { Lang } from "../i18n";

export type Digits = "latn" | "arab";

/** تنسيق الأرقام حسب اللغة ونظام الأرقام المختار (لاتيني افتراضيًا). */
export function formatNumber(
  value: number,
  lang: Lang,
  digits: Digits,
  fractionDigits = 0,
): string {
  return new Intl.NumberFormat(`${lang}-u-nu-${digits}`, {
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: fractionDigits,
  }).format(value);
}
