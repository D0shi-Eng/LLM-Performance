import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { FitMeter } from "../components/FitMeter";
import { ProfileEditor } from "../components/ProfileEditor";
import { ServerControls } from "../components/ServerControls";
import { useFormat } from "../hooks/useFormat";
import { notifyProfilesChanged } from "../hooks/useProfiles";
import {
  errorOf,
  getProfile,
  importRunning,
  listProfiles,
  type Profile,
  saveProfile,
  type ServerSnapshot,
} from "../lib/control";

interface Props {
  snapshot: ServerSnapshot | null;
}

interface Notice {
  tone: "ok" | "error";
  key: string;
  params?: Record<string, unknown>;
}

/** صفحة النماذج: قائمة الملفات، المحرر، تقدير الذاكرة، والتشغيل. */
export function Models({ snapshot }: Props) {
  const { t } = useTranslation();
  const format = useFormat();
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [selected, setSelected] = useState<Profile | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);

  const refresh = useCallback(async (focusId?: string) => {
    const items = await listProfiles();
    setProfiles(items);
    const id = focusId ?? items[0]?.id;
    setSelected(id ? await getProfile(id) : null);
  }, []);

  useEffect(() => {
    refresh().catch(() => setProfiles([]));
  }, [refresh]);

  const run = async (action: () => Promise<Notice | void>) => {
    setNotice(null);
    try {
      const result = await action();
      if (result) setNotice(result);
    } catch (error) {
      setNotice({ tone: "error", ...errorOf(error) });
    }
  };

  const onImport = () =>
    run(async () => {
      const { ids, skipped = [] } = await importRunning();
      if (skipped.length > 0 && ids.length === 0) {
        const reasons = skipped.map((item) => `PID ${item.pid}: ${item.reason}`).join(" · ");
        return { tone: "error", key: "models.skipped", params: { n: skipped.length, reasons } };
      }
      if (ids.length === 0) return { tone: "ok", key: "models.nothing_running" };
      await refresh(ids[0]);
      notifyProfilesChanged();
      return { tone: "ok", key: "models.imported", params: { ids: ids.join("، ") } };
    });

  const onSave = (draft: Profile) =>
    run(async () => {
      const saved = await saveProfile(draft);
      await refresh(saved.id);
      notifyProfilesChanged();
      return { tone: "ok", key: "models.saved", params: { v: saved.version } };
    });

  return (
    <div className="page page-models">
      <aside className="card profile-list" aria-label={t("models.title")}>
        <header className="card-header">
          <h2>{t("models.title")}</h2>
        </header>
        <button type="button" className="button-secondary" onClick={() => void onImport()}>
          {t("models.import")}
        </button>
        <ul>
          {profiles.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                className="profile-item"
                aria-current={item.id === selected?.id ? "true" : undefined}
                onClick={() => void run(async () => setSelected(await getProfile(item.id)))}
              >
                <bdi dir="ltr" className="ltr">
                  {item.id}
                </bdi>
                <span className="muted">{t("control.version", { v: item.version })}</span>
              </button>
            </li>
          ))}
        </ul>
      </aside>

      <section className="model-main">
        {notice ? (
          <p className={`alert alert-${notice.tone}`} role={notice.tone === "error" ? "alert" : "status"}>
            {t(notice.key, notice.params ?? {})}
          </p>
        ) : null}
        {selected ? (
          <>
            <div className="card">
              <header className="card-header">
                <h2>
                  <bdi dir="ltr" className="ltr">
                    {selected.id}
                  </bdi>{" "}
                  · {t("control.version", { v: selected.version })}
                </h2>
              </header>
              <ServerControls snapshot={snapshot} profile={selected} />
            </div>
            <div className="model-columns">
              <ProfileEditor key={`${selected.id}-${selected.version}`} profile={selected} onSave={onSave} />
              <FitMeter fit={selected.fit} format={format} />
            </div>
          </>
        ) : (
          <p className="muted">{t("models.empty")}</p>
        )}
      </section>
    </div>
  );
}
