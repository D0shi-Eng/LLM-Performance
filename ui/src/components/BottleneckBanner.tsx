import { useTranslation } from "react-i18next";

import type { Gpu } from "../lib/telemetry";

interface Props {
  gpu: Gpu | null;
  format: (value: number, fractionDigits?: number) => string;
}

/** يشرح بلغة المستخدم لماذا لا يعمل الكرت بأقصى تردد الآن. */
export function BottleneckBanner({ gpu, format }: Props) {
  const { t } = useTranslation();
  if (!gpu?.bottleneck) return null;
  return (
    <div className="banner banner-warn" role="status">
      <strong>{t("bottleneck.title")}</strong>
      <span>{t(`bottleneck.${gpu.bottleneck}`, { limit: format(gpu.power_limit_w) })}</span>
    </div>
  );
}
