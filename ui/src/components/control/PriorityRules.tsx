import { useState } from "react";
import { useTranslation } from "react-i18next";

import type { TweakValue, TweakView } from "../../lib/tweaks";

interface Props {
  tweaks: TweakView[];
  helperRunning: boolean;
  busy: boolean;
  onApply: (tweak: string, target: string, value: TweakValue) => void;
}

const LEVELS = ["normal", "above_normal", "high"] as const;
const EXE_NAME = /^[\w.-]{1,64}\.exe$/i;

/** أولوية دائمة للبرامج (خادم النماذج أو الألعاب) يطبّقها ويندوز عند كل تشغيل. */
export function PriorityRules({ tweaks, helperRunning, busy, onApply }: Props) {
  const { t } = useTranslation();
  const [draft, setDraft] = useState("");
  const rules = tweaks.filter((tweak) => tweak.id === "process_priority");
  const locked = busy || !helperRunning;
  const draftValid = EXE_NAME.test(draft.trim());

  return (
    <section className="card" aria-labelledby="priority-title">
      <header className="card-header">
        <h2 id="priority-title">{t("center.priority.title")}</h2>
      </header>
      <p className="muted">{t("center.priority.desc")}</p>
      <ul className="tweak-list">
        {rules.map((rule) => (
          <li key={rule.target} className="tweak-row">
            <div className="tweak-text">
              <strong>
                <bdi>{rule.target}</bdi>
              </strong>
            </div>
            <select
              aria-label={rule.target}
              value={String(rule.value ?? "")}
              disabled={locked}
              onChange={(event) => onApply("process_priority", rule.target, event.target.value)}
            >
              {/* إزالة القاعدة تتم بالتراجع من السجل، فيعود الأصل كما كان تمامًا */}
              <option value="" disabled>
                {t("center.priority.levels.none")}
              </option>
              {LEVELS.map((level) => (
                <option key={level} value={level}>
                  {t(`center.priority.levels.${level}`)}
                </option>
              ))}
            </select>
          </li>
        ))}
      </ul>
      <form
        className="actions"
        onSubmit={(event) => {
          event.preventDefault();
          onApply("process_priority", draft.trim(), "above_normal");
          setDraft("");
        }}
      >
        <input
          dir="ltr"
          value={draft}
          maxLength={68}
          placeholder={t("center.priority.add_placeholder")}
          aria-label={t("center.priority.add_placeholder")}
          disabled={locked}
          onChange={(event) => setDraft(event.target.value)}
        />
        <button type="submit" className="button-secondary" disabled={locked || !draftValid}>
          {t("center.priority.add")}
        </button>
      </form>
    </section>
  );
}
