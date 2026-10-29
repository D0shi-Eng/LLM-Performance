import { useTranslation } from "react-i18next";

import { useFormat } from "../../hooks/useFormat";
import { type DownloadState, sizeGb } from "../../lib/library";

interface Props {
  state: DownloadState;
  onCancel: () => void;
}

/** حالة التنزيل الحالي: تقدم وسرعة، أو النتيجة (ملف إعدادات جاهز، فشل، إلغاء). */
export function DownloadBar({ state, onCancel }: Props) {
  const { t } = useTranslation();
  const format = useFormat();
  const percent = state.total ? Math.min(100, (state.done / state.total) * 100) : 0;
  const finished = state.status !== "downloading";

  return (
    <section className="card download-bar" aria-labelledby="download-title">
      <header className="card-header">
        <h2 id="download-title">
          <bdi>{state.path}</bdi>
        </h2>
        <span className={`pill pill-download-${state.status}`} role="status">
          {t(`library.status.${state.status}`)}
        </span>
      </header>
      <progress max={100} value={percent} aria-label={t("library.progress")} />
      <p className="muted">
        {t("library.progress_detail", {
          done: format(sizeGb(state.done), 2),
          total: format(sizeGb(state.total), 2),
          speed: format(state.speed_bps / 1024 ** 2, 1),
        })}
      </p>
      {state.status === "done" ? (
        <p className="alert alert-info">
          {state.profile_id ? t("library.profile_created", { id: state.profile_id }) : t("library.no_binary")}
        </p>
      ) : null}
      {state.error ? <p className="alert alert-error">{t(`codes.${state.error.replace(/\./g, "_")}`)}</p> : null}
      {!finished ? (
        <div className="actions">
          <button type="button" className="button-danger" onClick={onCancel}>
            {t("library.cancel")}
          </button>
        </div>
      ) : null}
    </section>
  );
}
