import { useTranslation } from "react-i18next";

import { TOKEN_HEADER } from "../lib/api";
import { getToken } from "../lib/token";

/** تنزيل قياسات الجلسة كـ CSV؛ نستخدم fetch لأن الرابط المباشر لا يحمل الرمز. */
export function ExportCsvButton() {
  const { t } = useTranslation();

  const download = async () => {
    const response = await fetch("/api/telemetry/export.csv", {
      headers: { [TOKEN_HEADER]: await getToken() },
    });
    if (!response.ok) return;
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement("a");
    link.href = url;
    link.download = "llmperf-session.csv";
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <button type="button" className="button-secondary" onClick={() => void download()}>
      {t("common.export_csv")}
    </button>
  );
}
