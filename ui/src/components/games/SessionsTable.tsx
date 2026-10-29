import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { useFormat } from "../../hooks/useFormat";
import { type CaptureSession, changePct, fetchSessionDetail, formatStamp, type SessionDetail } from "../../lib/games";
import { FrameTimeChart } from "./FrameTimeChart";

interface Props {
  sessions: CaptureSession[];
}

/** جلسات الالتقاط: المتوسط وأدنى 1% و0.1% والتقطيع، مع مقارنة جلستين (قبل/بعد تغيير). */
export function SessionsTable({ sessions }: Props) {
  const { t } = useTranslation();
  const format = useFormat();
  const [selected, setSelected] = useState<string[]>([]);
  const [details, setDetails] = useState<Record<string, SessionDetail>>({});

  // تفاصيل الرسم تُجلب عند اختيار الجلسة فقط؛ الجلسة المكتملة لا تتغير فتُحفظ
  useEffect(() => {
    for (const file of selected) {
      if (details[file]) continue;
      fetchSessionDetail(file)
        .then((detail) => setDetails((current) => ({ ...current, [file]: detail })))
        .catch(() => undefined);
    }
  }, [selected, details]);
  const toggle = (file: string) =>
    setSelected((current) =>
      current.includes(file) ? current.filter((item) => item !== file) : [...current, file].slice(-2),
    );
  const pair = selected
    .map((file) => sessions.find((session) => session.file === file))
    .filter((session): session is CaptureSession => Boolean(session?.stats));

  return (
    <section className="card" aria-labelledby="sessions-title">
      <header className="card-header">
        <h2 id="sessions-title">{t("games.sessions.title")}</h2>
        <span className="muted">{t("games.sessions.select_two")}</span>
      </header>
      {pair.length === 2 ? <Comparison before={pair[0]} after={pair[1]} /> : null}
      <FrameTimeChart details={selected.map((file) => details[file]).filter(Boolean)} />
      {sessions.length === 0 ? (
        <p className="muted">{t("games.sessions.empty")}</p>
      ) : (
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th />
                <th>{t("games.sessions.when")}</th>
                <th>{t("games.sessions.game")}</th>
                <th className="num">{t("games.sessions.avg")}</th>
                <th className="num">{t("games.sessions.low1")}</th>
                <th className="num">{t("games.sessions.low01")}</th>
                <th className="num">{t("games.sessions.p99")}</th>
                <th className="num">{t("games.sessions.stutters")}</th>
                <th className="num">{t("games.sessions.temp")}</th>
                <th className="num">{t("games.sessions.clock")}</th>
                <th className="num">{t("games.sessions.power")}</th>
              </tr>
            </thead>
            <tbody>
              {sessions.map((session) => (
                <tr key={session.file}>
                  <td>
                    <input
                      type="checkbox"
                      aria-label={session.file}
                      disabled={!session.stats}
                      checked={selected.includes(session.file)}
                      onChange={() => toggle(session.file)}
                    />
                  </td>
                  <td className="num">{formatStamp(session.started)}</td>
                  <td>
                    <bdi>{session.process}</bdi>
                  </td>
                  {session.stats ? (
                    <>
                      <td className="num strong">{format(session.stats.avg_fps, 1)}</td>
                      <td className="num">{format(session.stats.low_1_fps, 1)}</td>
                      <td className="num">{format(session.stats.low_01_fps, 1)}</td>
                      <td className="num">{format(session.stats.p99_ms, 2)}</td>
                      <td className="num">{format(session.stats.stutters)}</td>
                      <SensorCells session={session} />
                    </>
                  ) : (
                    <td colSpan={8} className="muted">
                      {t(`games.sessions.state_${session.state}`)}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function Comparison({ before, after }: { before: CaptureSession; after: CaptureSession }) {
  const { t } = useTranslation();
  const format = useFormat();
  if (!before.stats || !after.stats) return null;
  const rows = [
    ["avg", before.stats.avg_fps, after.stats.avg_fps],
    ["low1", before.stats.low_1_fps, after.stats.low_1_fps],
    ["low01", before.stats.low_01_fps, after.stats.low_01_fps],
  ] as const;
  return (
    <ul className="compare-list" aria-label={t("games.sessions.compare")}>
      {rows.map(([key, a, b]) => {
        const delta = changePct(a, b);
        return (
          <li key={key}>
            <span>{t(`games.sessions.${key}`)}</span>
            <bdi>
              {format(a, 1)} → {format(b, 1)}
            </bdi>
            <strong className={delta >= 0 ? "delta-up" : "delta-down"}>
              <bdi>
                {delta >= 0 ? "+" : ""}
                {format(delta, 1)}%
              </bdi>
            </strong>
          </li>
        );
      })}
    </ul>
  );
}

/** الحساسات أثناء الالتقاط: أعلى حرارة، متوسط التردد والطاقة، وتنبيه الاختناق. */
function SensorCells({ session }: { session: CaptureSession }) {
  const { t } = useTranslation();
  const format = useFormat();
  const sensors = session.sensors;
  if (!sensors) {
    return (
      <td colSpan={3} className="muted">
        —
      </td>
    );
  }
  return (
    <>
      <td className="num">
        {format(sensors.gpu_temp_max_c)}°
        {sensors.throttled ? <span className="pill pill-change-failed">{t("games.sessions.throttled")}</span> : null}
      </td>
      <td className="num">{format(sensors.gpu_clock_avg_mhz)}</td>
      <td className="num">{format(sensors.gpu_power_avg_w)}</td>
    </>
  );
}
