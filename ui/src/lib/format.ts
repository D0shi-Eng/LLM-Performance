import type { Lang } from "../i18n";

/** الأرقام لاتينية دائمًا (123) في اللغتين، مع فواصل الآلاف والكسور حسب اللغة. */
export function formatNumber(value: number, lang: Lang, fractionDigits = 0): string {
  return new Intl.NumberFormat(`${lang}-u-nu-latn`, {
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: fractionDigits,
  }).format(value);
}
