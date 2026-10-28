import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { errorOf } from "../lib/control";
import { type Discovery, scanServers, watchServer } from "../lib/discovery";

/** الخوادم المحلية المكتشفة تلقائيًا؛ أي خادم llama.cpp يمكن مراقبته بنقرة. */
export function DiscoveryPanel() {
  const { t } = useTranslation();
  const [state, setState] = useState<Discovery | null>(null);
  const [scanning, setScanning] = useState(false);
  const [problem, setProblem] = useState<{ key: string; params: Record<string, unknown> } | null>(null);

  const scan = async () => {
    setScanning(true);
    setProblem(null);
    try {
      setState(await scanServers());
    } catch (error) {
      setProblem(errorOf(error));
    } finally {
      setScanning(false);
    }
  };

  // فحص واحد عند فتح اللوحة؛ بعده بالطلب فقط حتى لا نطرق منافذ التطبيقات الأخرى باستمرار
  useEffect(() => {
    void scan();
  }, []);

  const watch = async (url: string) => {
    setProblem(null);
    try {
      setState(await watchServer(url));
    } catch (error) {
      setProblem(errorOf(error));
    }
  };

  return (
    <section className="card detail-card" aria-labelledby="discovery-title">
      <header className="card-header">
        <h2 id="discovery-title">{t("discovery.title")}</h2>
        <button type="button" className="button-secondary" disabled={scanning} onClick={() => void scan()}>
          {scanning ? t("discovery.scanning") : t("discovery.scan")}
        </button>
      </header>
      {problem ? (
        <p className="alert alert-error" role="alert">
          {t(problem.key, problem.params)}
        </p>
      ) : null}
      {state && state.servers.length === 0 ? <p className="muted">{t("discovery.empty")}</p> : null}
      <ul className="server-list">
        {state?.servers.map((server) => {
          const watched = server.url === state.watched;
          return (
            <li key={server.port} className={watched ? "server-item watched" : "server-item"}>
              <div className="server-item-head">
                <span className={`kind kind-${server.kind.replace(".", "")}`}>
                  {t(`discovery.kinds.${server.kind}`, { defaultValue: server.kind })}
                </span>
                <bdi dir="ltr" className="ltr">
                  :{server.port}
                </bdi>
                {server.monitorable ? (
                  watched ? (
                    <span className="pill pill-ready">{t("discovery.watching")}</span>
                  ) : (
                    <button type="button" className="button-link" onClick={() => void watch(server.url)}>
                      {t("discovery.watch")}
                    </button>
                  )
                ) : null}
              </div>
              <div className="server-item-body">
                <bdi dir="ltr" className="ltr">
                  {server.models.slice(0, 3).join(" · ") || server.process}
                </bdi>
                {server.models.length > 3 ? (
                  <span className="muted"> {t("discovery.models", { n: server.models.length })}</span>
                ) : null}
                {server.loaded.length > 0 ? (
                  <p className="muted">{t("discovery.loaded", { names: server.loaded.join("، ") })}</p>
                ) : null}
              </div>
            </li>
          );
        })}
      </ul>
      <p className="muted">{t("discovery.monitor_only_llama")}</p>
    </section>
  );
}
