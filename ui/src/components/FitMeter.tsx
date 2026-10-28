import { useTranslation } from "react-i18next";

import type { Fit } from "../lib/control";

interface Props {
  fit: Fit | null | undefined;
  format: (value: number, fractionDigits?: number) => string;
}

/** مقياس الذاكرة: تفصيل التقدير مقابل المتاح، بالأرقام وبشريط مقسّم. */
export function FitMeter({ fit, format }: Props) {
  const { t } = useTranslation();
  if (!fit) return null;
  const { estimate } = fit;
  const scale = Math.max(estimate.total_mb, fit.free_mb ?? 0, 1);
  const parts = [
    { key: "weights", mb: estimate.weights_mb },
    { key: "kv", mb: estimate.kv_mb },
    { key: "mmproj", mb: estimate.mmproj_mb },
    { key: "overhead", mb: estimate.overhead_mb },
  ].filter((part) => part.mb > 0);
  const verdict = fit.fits === null ? "unknown" : fit.fits ? "fits" : "no_fit";

  return (
    <section className="card fit-card" aria-labelledby="fit-title">
      <header className="card-header">
        <h2 id="fit-title">{t("fit.title")}</h2>
        <span className={`pill pill-fit-${verdict}`}>{t(`fit.${verdict}`)}</span>
      </header>
      <div className="fit-bar" dir="ltr" aria-hidden="true">
        {parts.map((part) => (
          <span
            key={part.key}
            className={`fit-part fit-${part.key}`}
            style={{ inlineSize: `${(part.mb / scale) * 100}%` }}
          />
        ))}
        {fit.free_mb !== null ? (
          <span className="fit-free-marker" style={{ insetInlineStart: `${(fit.free_mb / scale) * 100}%` }} />
        ) : null}
      </div>
      <dl className="fit-legend">
        {parts.map((part) => (
          <div key={part.key}>
            <dt>
              <span className={`swatch fit-${part.key}`} />
              {t(`fit.${part.key}`)}
            </dt>
            <dd>
              <bdi>{format(part.mb)} MB</bdi>
            </dd>
          </div>
        ))}
        <div className="fit-total">
          <dt>{t("fit.need")}</dt>
          <dd>
            <bdi>{format(estimate.total_mb)} MB</bdi>
          </dd>
        </div>
        <div className="fit-total">
          <dt>{t("fit.free")}</dt>
          <dd>
            <bdi>{fit.free_mb === null ? "—" : `${format(fit.free_mb)} MB`}</bdi>
          </dd>
        </div>
      </dl>
      <p className="muted">{t("fit.note")}</p>
    </section>
  );
}
