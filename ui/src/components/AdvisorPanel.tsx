import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { type Advice, applyAdvice, fetchAdvice } from "../lib/advisor";
import { errorOf } from "../lib/control";

const REFRESH_MS = 30_000;

/** يعزل القيم التقنية (أسماء خوادم، منافذ، مسارات) بعلامتي FSI/PDI حتى لا يبعثرها اتجاه الجملة. */
function isolate(params: Record<string, unknown>): Record<string, string> {
  return Object.fromEntries(Object.entries(params).map(([key, value]) => [key, `\u2068${String(value)}\u2069`]));
}

/** المستشار: توصيات من حالة الجهاز الفعلية، والإصلاح الآمن بنقرة من المستخدم نفسه. */
export function AdvisorPanel() {
  const { t } = useTranslation();
  const [items, setItems] = useState<Advice[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<{ key: string; params: Record<string, unknown> } | null>(null);

  const refresh = useCallback(() => {
    fetchAdvice()
      .then((list) => setItems(Array.isArray(list) ? list : []))
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, REFRESH_MS);
    return () => clearInterval(timer);
  }, [refresh]);

  const apply = async (action: string) => {
    setBusy(true);
    setProblem(null);
    try {
      setItems(await applyAdvice(action));
    } catch (error) {
      setProblem(errorOf(error));
    } finally {
      setBusy(false);
    }
  };

  if (items === null) return null;
  return (
    <section className="card advisor-card" aria-labelledby="advisor-title">
      <header className="card-header">
        <h2 id="advisor-title">{t("advisor.title")}</h2>
      </header>
      {problem ? (
        <p className="alert alert-error" role="alert">
          {t(problem.key, problem.params)}
        </p>
      ) : null}
      {items.length === 0 ? (
        <p className="muted">{t("advisor.empty")}</p>
      ) : (
        <ul className="advice-list">
          {items.map((item) => (
            <li key={item.code} className={`advice advice-${item.severity}`}>
              <span className="advice-dot" aria-hidden="true" />
              <p>{t(`advisor.items.${item.code.replace(/\./g, "_")}`, isolate(item.params))}</p>
              {item.action ? (
                <button
                  type="button"
                  className="button-primary"
                  disabled={busy}
                  onClick={() => void apply(item.action!)}
                >
                  {t(`advisor.actions.${item.action}`)}
                </button>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
