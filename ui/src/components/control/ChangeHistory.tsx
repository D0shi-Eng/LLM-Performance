import { useTranslation } from "react-i18next";

import type { Lang } from "../../i18n";
import { formatDateTime } from "../../lib/format";
import type { Change } from "../../lib/tweaks";
import { describeValue, targetName } from "./describe";

interface Props {
  history: Change[];
  busy: boolean;
  helperRunning: boolean;
  onRevert: (id: number) => void;
  onRevertAll: () => void;
  onRestorePoint: () => void;
}

/** سجل التغييرات: كل تغيير بقيمته قبل وبعد، والتراجع عنه أو عن الكل، ونقطة استعادة. */
export function ChangeHistory({ history, busy, helperRunning, onRevert, onRevertAll, onRestorePoint }: Props) {
  const { t, i18n } = useTranslation();
  const lang = (i18n.language === "en" ? "en" : "ar") as Lang;
  const active = history.filter((change) => change.status === "applied");

  return (
    <section className="card history-card" aria-labelledby="history-title">
      <header className="card-header">
        <h2 id="history-title">{t("center.history.title")}</h2>
        <div className="toolbar">
          <button type="button" className="button-secondary" disabled={busy || !helperRunning} onClick={onRestorePoint}>
            {t("center.history.restore_point")}
          </button>
          <button type="button" className="button-danger" disabled={busy || active.length === 0} onClick={onRevertAll}>
            {t("center.history.revert_all")}
          </button>
        </div>
      </header>
      {history.length === 0 ? (
        <p className="muted">{t("center.history.empty")}</p>
      ) : (
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>{t("center.history.when")}</th>
                <th>{t("center.history.setting")}</th>
                <th>{t("center.history.change")}</th>
                <th>{t("center.history.status")}</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {history.map((change) => (
                <tr key={change.id}>
                  <td className="num">{formatDateTime(change.at * 1000, lang)}</td>
                  <td>
                    {t(`center.items.${change.tweak}.title`)}
                    {change.target ? (
                      <>
                        {" · "}
                        <bdi>{targetName(change.target)}</bdi>
                      </>
                    ) : null}
                  </td>
                  <td>
                    <bdi>{describeValue(t, change.tweak, change.before)}</bdi>
                    {" → "}
                    <bdi>{describeValue(t, change.tweak, change.after)}</bdi>
                  </td>
                  <td>
                    <span className={`pill pill-change-${change.status}`}>
                      {t(`center.history.statuses.${change.status}`)}
                    </span>
                    {change.error ? (
                      <span className="muted"> {t(`codes.${change.error.replace(/\./g, "_")}`)}</span>
                    ) : null}
                  </td>
                  <td>
                    {change.status === "applied" ? (
                      <button
                        type="button"
                        className="button-secondary"
                        disabled={busy}
                        onClick={() => onRevert(change.id)}
                      >
                        {t("center.history.revert")}
                      </button>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
