import type { Lang } from "../i18n";

/** الأرقام لاتينية دائمًا (123) في اللغتين، مع فواصل الآلاف والكسور حسب اللغة. */
export function formatNumber(value: number, lang: Lang, fractionDigits = 0): string {
  return new Intl.NumberFormat(`${lang}-u-nu-latn`, {
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: fractionDigits,
  }).format(value);
}

/** تاريخ ووقت قصيران بأرقام لاتينية في اللغتين. */
export function formatDateTime(epochMs: number, lang: Lang): string {
  return new Intl.DateTimeFormat(`${lang}-u-nu-latn`, {
    dateStyle: "short",
    timeStyle: "short",
  }).format(epochMs);
}
