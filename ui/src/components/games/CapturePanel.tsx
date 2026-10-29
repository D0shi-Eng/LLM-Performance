import { useState } from "react";
import { useTranslation } from "react-i18next";

import { CAPTURE_MAX_S, CAPTURE_MIN_S } from "../../lib/games";
import { NumberField } from "../NumberField";

interface Props {
  games: string[];
  running: string | null;
  presentmon: boolean;
  helperRunning: boolean;
  busy: boolean;
  recording: boolean;
  onCapture: (process: string, seconds: number) => void;
}

/** التقاط زمن الإطار للعبة تعمل الآن عبر PresentMon (يتطلب التحكم العميق). */
export function CapturePanel({ games, running, presentmon, helperRunning, busy, recording, onCapture }: Props) {
  const { t } = useTranslation();
  const [chosen, setChosen] = useState<string | null>(null);
  const [seconds, setSeconds] = useState(30);
  // اللعبة العاملة هي الاختيار الافتراضي حتى يختار المستخدم غيرها
  const target = chosen ?? running ?? games[0] ?? "";
  const validDuration = seconds >= CAPTURE_MIN_S && seconds <= CAPTURE_MAX_S;
  const blocked = !presentmon || !helperRunning || busy || recording || !target || !validDuration;

  return (
    <section className="card" aria-labelledby="capture-title">
      <header className="card-header">
        <h2 id="capture-title">{t("games.capture.title")}</h2>
        {recording ? (
          <span className="pill pill-loading" role="status">
            {t("games.capture.recording")}
          </span>
        ) : null}
      </header>
      <p className="muted">{t("games.capture.desc")}</p>
      {!presentmon ? <p className="alert alert-error">{t("games.capture.no_presentmon")}</p> : null}
      {presentmon && !helperRunning ? <p className="alert alert-info">{t("games.capture.needs_helper")}</p> : null}
      <div className="field-grid">
        <label className="field">
          <span>{t("games.capture.game")}</span>
          <select value={target} disabled={games.length === 0} onChange={(event) => setChosen(event.target.value)}>
            {games.map((game) => (
              <option key={game} value={game}>
                {game}
              </option>
            ))}
          </select>
        </label>
        <NumberField
          label={t("games.capture.seconds")}
          value={seconds}
          min={CAPTURE_MIN_S}
          max={CAPTURE_MAX_S}
          onChange={(value) => setSeconds(value ?? 0)}
        />
      </div>
      <div className="actions">
        <button type="button" className="button-primary" disabled={blocked} onClick={() => onCapture(target, seconds)}>
          {t("games.capture.start")}
        </button>
        {target && running !== target ? <span className="muted">{t("games.capture.not_running")}</span> : null}
      </div>
    </section>
  );
}
