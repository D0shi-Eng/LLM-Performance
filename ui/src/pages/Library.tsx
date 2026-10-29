import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { DownloadBar } from "../components/library/DownloadBar";
import { ModelsFolder } from "../components/library/ModelsFolder";
import { useFormat } from "../hooks/useFormat";
import { errorOf } from "../lib/control";
import {
  cancelDownload,
  downloadState,
  type DownloadState,
  type HubFileView,
  type HubModel,
  listFiles,
  searchModels,
  sizeGb,
  startDownload,
} from "../lib/library";
import "../styles/control.css";

const POLL_MS = 1000;

/** مكتبة النماذج: بحث GGUF في Hugging Face، تقدير الملاءمة قبل التنزيل، وتنزيل بملف جاهز. */
export function Library() {
  const { t } = useTranslation();
  const format = useFormat();
  const [query, setQuery] = useState("");
  const [models, setModels] = useState<HubModel[]>([]);
  const [repo, setRepo] = useState<string | null>(null);
  const [files, setFiles] = useState<HubFileView[]>([]);
  const [download, setDownload] = useState<DownloadState | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<{ key: string; params: Record<string, unknown> } | null>(null);

  const refreshDownload = useCallback(() => {
    downloadState()
      .then(setDownload)
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    refreshDownload();
    const timer = window.setInterval(refreshDownload, POLL_MS);
    return () => window.clearInterval(timer);
  }, [refreshDownload]);

  const run = async (action: () => Promise<void>) => {
    setBusy(true);
    setProblem(null);
    try {
      await action();
    } catch (error) {
      setProblem(errorOf(error));
    } finally {
      setBusy(false);
    }
  };

  const downloading = download?.status === "downloading";

  return (
    <div className="page page-library">
      {problem ? (
        <p className="alert alert-error" role="alert">
          {t(problem.key, problem.params)}
        </p>
      ) : null}
      {download ? <DownloadBar state={download} onCancel={() => void cancelDownload().then(refreshDownload)} /> : null}
      <div className="control-grid">
        <section className="card" aria-labelledby="library-search-title">
          <header className="card-header">
            <h2 id="library-search-title">{t("library.search_title")}</h2>
          </header>
          <ModelsFolder />
          <form
            className="actions"
            onSubmit={(event) => {
              event.preventDefault();
              void run(async () => setModels(await searchModels(query)));
            }}
          >
            <input
              dir="ltr"
              value={query}
              maxLength={80}
              placeholder={t("library.placeholder")}
              aria-label={t("library.placeholder")}
              onChange={(event) => setQuery(event.target.value)}
            />
            <button type="submit" className="button-primary" disabled={busy || query.trim().length < 2}>
              {t("library.search")}
            </button>
          </form>
          <ul className="tweak-list">
            {models.map((model) => (
              <li key={model.id} className="tweak-row">
                <div className="tweak-text">
                  <strong>
                    <bdi>{model.id}</bdi>
                  </strong>
                  <span className="muted">{t("library.downloads", { count: model.downloads })}</span>
                </div>
                <button
                  type="button"
                  className={repo === model.id ? "button-primary" : "button-secondary"}
                  disabled={busy}
                  onClick={() =>
                    void run(async () => {
                      setRepo(model.id);
                      setFiles(await listFiles(model.id));
                    })
                  }
                >
                  {t("library.files")}
                </button>
              </li>
            ))}
          </ul>
        </section>
        <section className="card" aria-labelledby="library-files-title">
          <header className="card-header">
            <h2 id="library-files-title">{repo ? <bdi>{repo}</bdi> : t("library.files_title")}</h2>
          </header>
          <p className="muted">{t("library.fit_note")}</p>
          <ul className="tweak-list">
            {files.map((file) => (
              <li key={file.path} className="tweak-row">
                <div className="tweak-text">
                  <strong>
                    <bdi>{file.path}</bdi>
                  </strong>
                  <span className="muted">{t("library.size", { gb: format(sizeGb(file.size), 1) })}</span>
                  <span className={`pill pill-fit-${file.fit}`}>{t(`library.fit.${file.fit}`)}</span>
                </div>
                <button
                  type="button"
                  className="button-primary"
                  disabled={busy || downloading || file.fit === "too_big"}
                  onClick={() =>
                    void run(async () => {
                      setDownload(await startDownload(repo ?? "", file.path));
                    })
                  }
                >
                  {t("library.download")}
                </button>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
