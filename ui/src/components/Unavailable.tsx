import { useTranslation } from "react-i18next";

/** عنصر نائب موحّد لأي قيمة لا يمكن قراءتها الآن. */
export function Unavailable() {
  const { t } = useTranslation();
  return <span className="unavailable">{t("common.unavailable")}</span>;
}
