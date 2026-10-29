import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

interface Props {
  value: number;
  bounds: [number, number, number];
  disabled: boolean;
  onApply: (watts: number) => void;
}

/** حد طاقة الكرت: منزلق ضمن حدود التعريف الفعلية، مع زر تطبيق صريح وعودة للافتراضي. */
export function PowerLimit({ value, bounds, disabled, onApply }: Props) {
  const { t } = useTranslation();
  const [min, max, fallback] = bounds;
  const [draft, setDraft] = useState(value);

  // القيمة الفعلية تتغير بعد التطبيق أو التراجع؛ المسودة تتبعها
  useEffect(() => setDraft(value), [value]);

  return (
    <div className="power-limit">
      <input
        type="range"
        min={min}
        max={max}
        step={1}
        value={draft}
        disabled={disabled}
        aria-label={t("center.items.gpu_power_limit.title")}
        onChange={(event) => setDraft(Number(event.target.value))}
      />
      <span className="power-value">{t("center.values.watts", { watts: draft })}</span>
      <span className="muted">{t("center.range", { min, max, fallback })}</span>
      <div className="actions">
        <button
          type="button"
          className="button-primary"
          disabled={disabled || draft === value}
          onClick={() => onApply(draft)}
        >
          {t("center.apply")}
        </button>
        <button
          type="button"
          className="button-secondary"
          disabled={disabled || value === fallback}
          onClick={() => onApply(fallback)}
        >
          {t("center.reset_default")}
        </button>
      </div>
    </div>
  );
}
