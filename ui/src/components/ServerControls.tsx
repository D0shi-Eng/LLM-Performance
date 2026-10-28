import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import {
  BUSY_STATES,
  errorOf,
  listProfiles,
  type Profile,
  type ServerSnapshot,
  startServer,
  stopServer,
} from "../lib/control";

interface Props {
  snapshot: ServerSnapshot | null;
  /** عند تمريره يُثبَّت الملف (صفحة النماذج)؛ وإلا يُعرض اختيار الملف (النظرة العامة) */
  profile?: Profile;
}

interface Problem {
  key: string;
  params: Record<string, unknown>;
}

/** تشغيل وإيقاف الخادم المُدار مع رسالة الرفض المترجمة بأرقامها. */
export function ServerControls({ snapshot, profile }: Props) {
  const { t } = useTranslation();
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [chosen, setChosen] = useState<string>("");
  const [problem, setProblem] = useState<Problem | null>(null);
  const state = snapshot?.state ?? "stopped";
  const busy = BUSY_STATES.includes(state);
  const running = state === "ready" || busy;

  useEffect(() => {
    if (profile) return;
    listProfiles()
      .then((items) => {
        setProfiles(items);
        setChosen((current) => current || items[0]?.id || "");
      })
      .catch(() => setProfiles([]));
  }, [profile]);

  const target = profile?.id ?? chosen;
  const failure = snapshot?.state === "error" && snapshot.error_code ? snapshot : null;

  const act = async (action: () => Promise<unknown>) => {
    setProblem(null);
    try {
      await action();
    } catch (error) {
      setProblem(errorOf(error));
    }
  };

  return (
    <div className="server-controls">
      <div className="control-row">
        {profile || profiles.length === 0 ? null : (
          <label className="field-inline">
            <span>{t("control.profile")}</span>
            <select
              value={chosen}
              onChange={(event) => setChosen(event.target.value)}
              disabled={running || profiles.length === 0}
            >
              {profiles.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.id}
                </option>
              ))}
            </select>
          </label>
        )}
        <span className="muted">{t("control.title")}</span>
        <span className={`pill pill-${state}`}>{t(`control.state.${state}`)}</span>
        {running ? (
          <button type="button" className="button-danger" disabled={busy} onClick={() => void act(stopServer)}>
            {t("control.stop")}
          </button>
        ) : (
          <button
            type="button"
            className="button-primary"
            disabled={!target}
            onClick={() => void act(() => startServer(target, profile?.version))}
          >
            {t("control.start")}
          </button>
        )}
      </div>
      {!profile && profiles.length === 0 ? <p className="muted">{t("control.no_profiles")}</p> : null}
      {problem ? (
        <p className="alert alert-error" role="alert">
          {t(problem.key, problem.params)}
        </p>
      ) : null}
      {failure ? (
        <p className="alert alert-error" role="alert">
          {t(`codes.${failure.error_code!.replace(/\./g, "_")}`, failure.error_params)}
        </p>
      ) : null}
    </div>
  );
}
