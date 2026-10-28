import { useTranslation } from "react-i18next";

import type { Bottleneck } from "../lib/bottleneck";

interface Props {
  bottleneck: Bottleneck | null;
  powerLimitW: number | null;
  format: (value: number, fractionDigits?: number) => string;
}

/** يشرح بلغة المستخدم لماذا لا يعمل الكرت بأقصى تردد الآن. */
export function BottleneckBanner({ bottleneck, powerLimitW, format }: Props) {
  const { t } = useTranslation();
  if (!bottleneck) return null;
  const limit = powerLimitW === null ? "—" : format(powerLimitW);
  return (
    <div className="banner banner-warn" role="status">
      <strong>{t("bottleneck.title")}</strong>
      <span>{t(`bottleneck.${bottleneck}`, { limit })}</span>
    </div>
  );
}
