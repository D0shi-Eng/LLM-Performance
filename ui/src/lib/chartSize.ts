/** نافذة الرسوم الحية بالثواني (5 دقائق) */
export const WINDOW_SECONDS = 300;

/** مساحة أسطورة uPlot أسفل الرسم */
export const LEGEND_SPACE = 34;
export const MIN_PLOT_HEIGHT = 160;

/** ارتفاع الرسم يملأ بطاقته: المساحة المتاحة ناقص الأسطورة، مع حد أدنى مقروء. */
export function plotHeight(containerHeight: number): number {
  return Math.max(MIN_PLOT_HEIGHT, Math.round(containerHeight - LEGEND_SPACE));
}
