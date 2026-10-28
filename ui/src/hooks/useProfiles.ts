import { useCallback, useEffect, useState } from "react";

import { listProfiles, type Profile } from "../lib/control";

const PROFILES_CHANGED = "llmperf:profiles-changed";

/** تُستدعى بعد أي استيراد أو حفظ أو تطبيق حتى تتحدث كل القوائم المفتوحة. */
export function notifyProfilesChanged(): void {
  window.dispatchEvent(new Event(PROFILES_CHANGED));
}

/** قائمة الملفات مشتركة بين اللوحات وتتحدث عند أي تغيير أو عند عودة التركيز للنافذة. */
export function useProfiles(): Profile[] {
  const [profiles, setProfiles] = useState<Profile[]>([]);

  const refresh = useCallback(() => {
    // أي رد غير قائمة (خطأ أو نسخة خلفية أقدم) يُعامل كقائمة فارغة بدل كسر اللوحة
    listProfiles()
      .then((items) => setProfiles(Array.isArray(items) ? items : []))
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    refresh();
    window.addEventListener(PROFILES_CHANGED, refresh);
    window.addEventListener("focus", refresh);
    return () => {
      window.removeEventListener(PROFILES_CHANGED, refresh);
      window.removeEventListener("focus", refresh);
    };
  }, [refresh]);

  return profiles;
}
