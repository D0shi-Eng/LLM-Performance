import { useTranslation } from "react-i18next";

export type Page = "overview" | "models" | "library" | "chat" | "lab" | "games" | "control" | "logs" | "settings";

const PAGES: readonly Page[] = ["overview", "models", "library", "chat", "lab", "games", "control", "logs", "settings"];

/** أيقونات بسيطة مرسومة: شبكة، طبقات، أسطر، ترس */
const ICONS: Record<Page, string> = {
  overview: "M3 3h8v8H3zM13 3h8v5h-8zM13 10h8v11h-8zM3 13h8v8H3z",
  models: "M12 2 2 7l10 5 10-5-10-5zm-10 10 10 5 10-5M2 17l10 5 10-5",
  lab: "M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-9V3M7.5 15h9",
  // سهم تنزيل فوق رف
  library: "M12 3v11M7 9l5 5 5-5M4 17v3h16v-3",
  // فقاعة حوار
  chat: "M4 5h16v11H9l-5 4z",
  // يد تحكم ألعاب
  games:
    "M6 9h12a4 4 0 0 1 4 4v1a4 4 0 0 1-7 2.6L13.5 15h-3L9 16.6A4 4 0 0 1 2 14v-1a4 4 0 0 1 4-4zM7 11v4M5 13h4M16 12h.01M18 14h.01",
  // منزلقات تحكم
  control: "M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M14 4v4M8 10v4M16 16v4",
  logs: "M4 5h16M4 10h16M4 15h10M4 20h7",
  settings:
    "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zm7.4-3a7.4 7.4 0 0 0-.1-1.2l2-1.6-2-3.4-2.4 1a7.6 7.6 0 0 0-2-1.2L14.5 3h-4l-.4 2.6a7.6 7.6 0 0 0-2 1.2l-2.4-1-2 3.4 2 1.6a7.4 7.4 0 0 0 0 2.4l-2 1.6 2 3.4 2.4-1a7.6 7.6 0 0 0 2 1.2l.4 2.6h4l.4-2.6a7.6 7.6 0 0 0 2-1.2l2.4 1 2-3.4-2-1.6c.1-.4.1-.8.1-1.2z",
};

interface Props {
  page: Page;
  onChange: (page: Page) => void;
}

/** شريط التنقل الجانبي؛ يقع في جهة البداية فينتقل لليمين في العربية تلقائيًا. */
export function NavRail({ page, onChange }: Props) {
  const { t } = useTranslation();
  return (
    <nav className="nav-rail" aria-label={t("nav.label")}>
      {PAGES.map((item) => (
        <button
          key={item}
          type="button"
          className="nav-item"
          aria-current={item === page ? "page" : undefined}
          onClick={() => onChange(item)}
        >
          <svg viewBox="0 0 24 24" aria-hidden="true" className="nav-icon">
            <path d={ICONS[item]} />
          </svg>
          <span>{t(`nav.${item}`)}</span>
        </button>
      ))}
    </nav>
  );
}
