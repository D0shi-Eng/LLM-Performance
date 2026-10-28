import "@fontsource/ibm-plex-sans-arabic/400.css";
import "@fontsource/ibm-plex-sans-arabic/600.css";
import "@fontsource/ibm-plex-sans/400.css";
import "@fontsource/ibm-plex-sans/600.css";
import "@fontsource/silkscreen/400.css";
import "@fontsource/geist-mono/400.css";
import "@fontsource/geist-mono/500.css";
import "uplot/dist/uPlot.min.css";
import "./styles/tokens.css";
import "./styles/app.css";
import "./styles/glass.css";

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./App";
import { AppSettingsProvider } from "./hooks/useAppSettings";
import { initI18n } from "./i18n";
import { applyLanguage } from "./lib/language";

// نبدأ بالعربية فورًا، ثم يحمّل التطبيق الإعداد المحفوظ من الخلفية
await initI18n("ar");
applyLanguage("ar");

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <AppSettingsProvider>
      <App />
    </AppSettingsProvider>
  </StrictMode>,
);
