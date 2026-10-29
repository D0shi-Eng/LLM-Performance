import { useState } from "react";
import { useTranslation } from "react-i18next";

import type { GamesState } from "../../lib/games";
import { Switch } from "../control/Switch";

interface Props {
  state: GamesState;
  candidates: string[];
  busy: boolean;
  onSave: (changes: Partial<Pick<GamesState, "games" | "free_vram" | "boost">>) => void;
}

const EXE_NAME = /^[\w.-]{1,64}\.exe$/i;

/** الألعاب المراقبة، وإخلاء ذاكرة الكرت من النموذج تلقائيًا أثناء اللعب. */
export function GameList({ state, candidates, busy, onSave }: Props) {
  const { t } = useTranslation();
  const [draft, setDraft] = useState("");
  const name = draft.trim();
  const duplicate = state.games.some((game) => game.toLowerCase() === name.toLowerCase());
  const valid = EXE_NAME.test(name) && !duplicate;

  return (
    <section className="card" aria-labelledby="games-title">
      <header className="card-header">
        <h2 id="games-title">{t("games.list.title")}</h2>
        {state.running ? (
          <span className="pill pill-helper-on" role="status">
            {t("games.list.running", { game: state.running })}
          </span>
        ) : null}
      </header>
      <div className="tweak-row">
        <div className="tweak-text">
          <strong>{t("games.list.free_vram")}</strong>
          <span className="muted">{t("games.list.free_vram_desc")}</span>
          {state.freed_profile ? (
            <span className="alert alert-info">{t("games.list.freed", { profile: state.freed_profile })}</span>
          ) : null}
        </div>
        <Switch
          label={t("games.list.free_vram")}
          checked={state.free_vram}
          disabled={busy}
          onChange={(next) => onSave({ free_vram: next })}
        />
      </div>
      <div className="tweak-row">
        <div className="tweak-text">
          <strong>{t("games.list.boost")}</strong>
          <span className="muted">{t("games.list.boost_desc")}</span>
          {state.boosted ? <span className="alert alert-info">{t("games.list.boosted")}</span> : null}
        </div>
        <Switch
          label={t("games.list.boost")}
          checked={state.boost}
          disabled={busy}
          onChange={(next) => onSave({ boost: next })}
        />
      </div>
      {candidates.length > 0 ? (
        <div className="candidates" aria-label={t("games.list.detected")}>
          <span className="muted">{t("games.list.detected")}</span>
          {candidates.map((candidate) => (
            <button
              key={candidate}
              type="button"
              className="button-secondary"
              disabled={busy}
              onClick={() => onSave({ games: [...state.games, candidate] })}
            >
              + <bdi>{candidate}</bdi>
            </button>
          ))}
        </div>
      ) : null}
      {state.games.length === 0 ? <p className="muted">{t("games.list.empty")}</p> : null}
      <ul className="tweak-list">
        {state.games.map((game) => (
          <li key={game} className="tweak-row">
            <strong>
              <bdi>{game}</bdi>
            </strong>
            <button
              type="button"
              className="button-secondary"
              disabled={busy}
              onClick={() => onSave({ games: state.games.filter((item) => item !== game) })}
            >
              {t("games.list.remove")}
            </button>
          </li>
        ))}
      </ul>
      <form
        className="actions"
        onSubmit={(event) => {
          event.preventDefault();
          onSave({ games: [...state.games, name] });
          setDraft("");
        }}
      >
        <input
          dir="ltr"
          value={draft}
          maxLength={68}
          placeholder={t("games.list.placeholder")}
          aria-label={t("games.list.placeholder")}
          disabled={busy}
          onChange={(event) => setDraft(event.target.value)}
        />
        <button type="submit" className="button-primary" disabled={busy || !valid}>
          {t("games.list.add")}
        </button>
      </form>
    </section>
  );
}
