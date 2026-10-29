import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";

import { ChangeHistory } from "../components/control/ChangeHistory";
import { HelperCard } from "../components/control/HelperCard";
import { PresetsCard } from "../components/control/PresetsCard";
import { PriorityRules } from "../components/control/PriorityRules";
import { ServicesCard } from "../components/control/ServicesCard";
import { StartupApps } from "../components/control/StartupApps";
import { SystemTweaks } from "../components/control/SystemTweaks";
import { useControl } from "../hooks/useControl";
import { activeBatches, applyPreset, revertPreset } from "../lib/presets";
import {
  applyTweak,
  createRestorePoint,
  disableHelper,
  enableHelper,
  revertAll,
  revertChange,
  type TweakValue,
} from "../lib/tweaks";
import "../styles/control.css";

// التثبيت يحدث في عملية منفصلة بعد موافقة UAC؛ نعيد الفحص على فترات قصيرة
const INSTALL_CHECKS_MS = [3000, 8000, 15000];

/** مركز التحكم: إعدادات ويندوز والكرت، برامج بدء التشغيل، الأولويات، والسجل. */
export function Control() {
  const { t } = useTranslation();
  const control = useControl();
  const timers = useRef<number[]>([]);
  const helperRunning = control.helper?.running === true;

  useEffect(() => () => timers.current.forEach((id) => window.clearTimeout(id)), []);

  const recheckSoon = () => {
    timers.current = INSTALL_CHECKS_MS.map((delay) => window.setTimeout(() => void control.refresh(), delay));
  };

  const apply = (tweak: string, target: string, value: TweakValue) =>
    void control.run(() => applyTweak(tweak, target, value), {
      key: "center.applied",
      params: {},
      tone: "info",
    });

  return (
    <div className="page page-control">
      {control.notice ? (
        <p className={`alert alert-${control.notice.tone}`} role={control.notice.tone === "error" ? "alert" : "status"}>
          {t(control.notice.key, control.notice.params)}
        </p>
      ) : null}
      <PresetsCard
        presets={control.presets}
        active={activeBatches(control.history)}
        helperRunning={helperRunning}
        busy={control.busy}
        onApply={(id) =>
          void control.run(async () => {
            const result = await applyPreset(id);
            return { key: "center.presets.applied", params: { count: result.applied }, tone: "info" };
          })
        }
        onUndo={(batch) => void control.run(() => revertPreset(batch))}
      />
      <div className="control-grid">
        <HelperCard
          helper={control.helper}
          busy={control.busy}
          onEnable={() => void control.run(enableHelper).then(recheckSoon)}
          onDisable={() => void control.run(disableHelper).then(recheckSoon)}
          onCheck={() => void control.refresh()}
        />
        <SystemTweaks
          group="system"
          tweaks={control.tweaks}
          helperRunning={helperRunning}
          busy={control.busy}
          onApply={apply}
        />
        <SystemTweaks
          group="privacy"
          tweaks={control.tweaks}
          helperRunning={helperRunning}
          busy={control.busy}
          onApply={apply}
        />
        <ServicesCard tweaks={control.tweaks} helperRunning={helperRunning} busy={control.busy} onApply={apply} />
        <StartupApps tweaks={control.tweaks} helperRunning={helperRunning} busy={control.busy} onApply={apply} />
        <PriorityRules tweaks={control.tweaks} helperRunning={helperRunning} busy={control.busy} onApply={apply} />
      </div>
      <ChangeHistory
        history={control.history}
        busy={control.busy}
        helperRunning={helperRunning}
        onRevert={(id) => void control.run(() => revertChange(id))}
        onRevertAll={() => void control.run(revertAll)}
        onRestorePoint={() =>
          void control.run(async () => {
            // ويندوز يسمح بنقطة واحدة كل 24 ساعة؛ "recent" ليست فشلًا بل معلومة
            const { outcome } = await createRestorePoint();
            return {
              key: `center.history.restore_${outcome}`,
              params: {},
              tone: "info",
            };
          })
        }
      />
    </div>
  );
}
