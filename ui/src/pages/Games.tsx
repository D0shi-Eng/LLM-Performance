import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { CapturePanel } from "../components/games/CapturePanel";
import { GameList } from "../components/games/GameList";
import { SessionsTable } from "../components/games/SessionsTable";
import { errorOf } from "../lib/control";
import {
  type CaptureSession,
  fetchCandidates,
  fetchGames,
  fetchSessions,
  type GamesState,
  saveGames,
  startCapture,
} from "../lib/games";
import { fetchHelper } from "../lib/tweaks";
import "../styles/control.css";

const POLL_MS = 3000;

/** وضع الألعاب: الألعاب المراقبة، إخلاء الكرت من النموذج، والتقاط زمن الإطار ومقارنته. */
export function Games() {
  const { t } = useTranslation();
  const [state, setState] = useState<GamesState | null>(null);
  const [sessions, setSessions] = useState<CaptureSession[]>([]);
  const [candidates, setCandidates] = useState<string[]>([]);
  const [helperRunning, setHelperRunning] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<{ key: string; params: Record<string, unknown> } | null>(null);

  const refresh = useCallback(async () => {
    const [games, list, helper, detected] = await Promise.all([
      fetchGames().catch(() => null),
      fetchSessions().catch(() => null),
      fetchHelper().catch(() => null),
      fetchCandidates().catch(() => null),
    ]);
    if (Array.isArray(detected)) setCandidates(detected);
    if (games) setState(games);
    if (Array.isArray(list)) setSessions(list);
    if (helper) setHelperRunning(helper.running);
  }, []);

  useEffect(() => {
    void refresh();
    // اللعبة العاملة وحالة الالتقاط تتغيران خارج الصفحة؛ تحديث دوري خفيف
    const timer = window.setInterval(() => void refresh(), POLL_MS);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const run = async (action: () => Promise<unknown>) => {
    setBusy(true);
    setProblem(null);
    try {
      await action();
    } catch (error) {
      setProblem(errorOf(error));
    } finally {
      await refresh();
      setBusy(false);
    }
  };

  if (state === null) return null;
  return (
    <div className="page page-games">
      {problem ? (
        <p className="alert alert-error" role="alert">
          {t(problem.key, problem.params)}
        </p>
      ) : null}
      <div className="control-grid">
        <GameList
          state={state}
          candidates={candidates}
          busy={busy}
          onSave={(changes) => void run(() => saveGames(changes))}
        />
        <CapturePanel
          games={state.games}
          running={state.running}
          presentmon={state.presentmon}
          helperRunning={helperRunning}
          busy={busy}
          recording={sessions.some((session) => session.state === "recording")}
          onCapture={(process, seconds) => void run(() => startCapture(process, seconds))}
        />
      </div>
      <SessionsTable sessions={sessions} />
    </div>
  );
}
