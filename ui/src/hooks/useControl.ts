import { useCallback, useEffect, useState } from "react";

import { errorOf } from "../lib/control";
import { fetchPresets, type Preset } from "../lib/presets";
import { type Change, fetchHelper, fetchHistory, fetchTweaks, type HelperStatus, type TweakView } from "../lib/tweaks";

export interface Notice {
  key: string;
  params: Record<string, unknown>;
  tone: "error" | "info";
}

export interface ControlState {
  tweaks: TweakView[];
  history: Change[];
  presets: Preset[];
  helper: HelperStatus | null;
  busy: boolean;
  notice: Notice | null;
  refresh: () => Promise<void>;
  /** ينفّذ إجراءً واحدًا ثم يحدّث كل شيء؛ الفشل يظهر كتنبيه مترجم. */
  run: (action: () => Promise<unknown>, success?: Notice) => Promise<void>;
}

function isNotice(value: unknown): value is Notice {
  return typeof value === "object" && value !== null && "key" in value && "tone" in value;
}

/** حالة مركز التحكم كاملة: الإعدادات، السجل، والمساعد، مع تنفيذ موحّد للإجراءات. */
export function useControl(): ControlState {
  const [tweaks, setTweaks] = useState<TweakView[]>([]);
  const [history, setHistory] = useState<Change[]>([]);
  const [presets, setPresets] = useState<Preset[]>([]);
  const [helper, setHelper] = useState<HelperStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);

  const refresh = useCallback(async () => {
    const [items, changes, status, previews] = await Promise.all([
      fetchTweaks().catch(() => null),
      fetchHistory().catch(() => null),
      fetchHelper().catch(() => null),
      fetchPresets().catch(() => null),
    ]);
    if (Array.isArray(previews)) setPresets(previews);
    if (Array.isArray(items)) setTweaks(items);
    if (Array.isArray(changes)) setHistory(changes);
    if (status) setHelper(status);
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const run = useCallback(
    async (action: () => Promise<unknown>, success?: Notice) => {
      setBusy(true);
      setNotice(null);
      try {
        const result = await action();
        // الإجراء قد يحدد تنبيهه بنفسه (مثل نتيجة نقطة الاستعادة)
        const shown = isNotice(result) ? result : success;
        if (shown) setNotice(shown);
      } catch (error) {
        setNotice({ ...errorOf(error), tone: "error" });
      } finally {
        await refresh();
        setBusy(false);
      }
    },
    [refresh],
  );

  return { tweaks, history, presets, helper, busy, notice, refresh, run };
}
