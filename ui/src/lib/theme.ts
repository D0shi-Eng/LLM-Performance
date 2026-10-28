export type Theme = "system" | "light" | "dark";

/** "system" يزيل السمة فيتبع المظهر إعداد ويندوز عبر prefers-color-scheme. */
export function applyTheme(theme: Theme): void {
  const root = document.documentElement;
  if (theme === "system") delete root.dataset.theme;
  else root.dataset.theme = theme;
}
