/** ارتفاع الرسم يتبع ارتفاع النافذة: ثلثها تقريبًا بين 220 و 520 بكسل. */
export function chartHeight(viewportHeight: number): number {
  return Math.round(Math.min(520, Math.max(220, viewportHeight * 0.34)));
}
