import { useEffect, useState } from "react";

interface Props {
  label: string;
  value: number | null;
  onChange: (value: number | null) => void;
  min?: number;
  max?: number;
  disabled?: boolean;
  /** يسمح بترك الحقل فارغًا (مثل خيار غير مضبوط في ملف الإعدادات) */
  optional?: boolean;
}

/**
 * حقل رقمي موحّد: نص بلوحة أرقام بدل type=number.
 * type=number داخل الأسطح الزجاجية في WebView2 يرسم القيمة الأولى خطأً قبل أول تفاعل،
 * كما أن أسهمه الافتراضية لا تتبع التصميم.
 */
export function NumberField({ label, value, onChange, min, max, disabled, optional }: Props) {
  const [text, setText] = useState(value === null ? "" : String(value));

  useEffect(() => {
    setText(value === null ? "" : String(value));
  }, [value]);

  const parsed = text.trim() === "" ? null : Number(text);
  const invalid =
    (parsed === null && !optional) ||
    (parsed !== null &&
      (!Number.isInteger(parsed) || (min !== undefined && parsed < min) || (max !== undefined && parsed > max)));

  return (
    <label className="field">
      <span>{label}</span>
      <input
        type="text"
        inputMode="numeric"
        dir="ltr"
        className={invalid ? "invalid" : undefined}
        aria-invalid={invalid}
        value={text}
        disabled={disabled}
        onChange={(event) => {
          const next = event.target.value.replace(/[^\d-]/g, "");
          setText(next);
          const number = next.trim() === "" ? null : Number(next);
          if (number === null || Number.isInteger(number)) onChange(number);
        }}
      />
    </label>
  );
}
