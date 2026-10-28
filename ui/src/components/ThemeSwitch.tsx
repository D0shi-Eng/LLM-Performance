import { useTranslation } from "react-i18next";

import { useAppSettings } from "../hooks/useAppSettings";
import type { Theme } from "../lib/theme";

const THEMES: readonly Theme[] = ["light", "system", "dark"];

/** شمس، شاشة، قمر */
const ICONS: Record<Theme, string> = {
  light: "M12 4V2m0 20v-2m8-8h2M2 12h2m13.7-5.7 1.4-1.4M4.9 19.1l1.4-1.4m0-11.4L4.9 4.9m14.2 14.2-1.4-1.4M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z",
  system: "M3 5h18v11H3zM8 20h8M12 16v4",
  dark: "M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z",
};

/** مبدّل المظهر؛ يطبّق فورًا عبر المصدر المشترك ويُحفظ في الخلفية. */
export function ThemeSwitch() {
  const { t } = useTranslation();
  const { theme, setTheme } = useAppSettings();

  return (
    <div className="theme-switch" role="group" aria-label={t("theme.label")}>
      {THEMES.map((item) => (
        <button
          key={item}
          type="button"
          aria-pressed={item === theme}
          aria-label={t(`theme.${item}`)}
          title={t(`theme.${item}`)}
          onClick={() => setTheme(item)}
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d={ICONS[item]} />
          </svg>
        </button>
      ))}
    </div>
  );
}
