import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import type { FlagValue, Profile } from "../lib/control";

interface Props {
  profile: Profile;
  onSave: (draft: Profile) => void;
}

const KV_TYPES = ["f16", "q8_0", "q4_0"] as const;

/** الخيارات الشائعة لها حقول مخصصة؛ أي خيار آخر يظهر في جدول الخيارات المتقدمة. */
const COMMON_FLAGS = [
  "-c",
  "-ngl",
  "--cache-type-k",
  "--cache-type-v",
  "-fa",
  "-np",
  "--metrics",
  "--no-mmproj-offload",
] as const;

type Flags = Record<string, FlagValue>;

function withFlag(flags: Flags, key: string, value: FlagValue | null): Flags {
  const next = { ...flags };
  if (value === null || value === false) delete next[key];
  else next[key] = value;
  return next;
}

function parseValue(text: string): FlagValue {
  return /^-?\d+$/.test(text.trim()) ? Number(text.trim()) : text;
}

/** يبني الأمر كما ستبنيه الخلفية حتى يرى المستخدم أثر كل تعديل فورًا. */
function previewArgv(profile: Profile, flags: Flags): string[] {
  const argv = [profile.binary, "-m", profile.model];
  if (profile.mmproj) argv.push("--mmproj", profile.mmproj);
  argv.push("--host", profile.host, "--port", String(profile.port));
  for (const [key, value] of Object.entries(flags)) {
    if (value === false) continue;
    argv.push(key);
    if (value !== true) argv.push(String(value));
  }
  return argv;
}

export function ProfileEditor({ profile, onSave }: Props) {
  const { t } = useTranslation();
  const [flags, setFlags] = useState<Flags>(profile.flags);
  const [newKey, setNewKey] = useState("");
  const [newValue, setNewValue] = useState("");
  const argv = useMemo(() => previewArgv(profile, flags), [profile, flags]);
  const advanced = Object.entries(flags).filter(([key]) => !COMMON_FLAGS.includes(key as never));

  const set = (key: string, value: FlagValue | null) => setFlags((current) => withFlag(current, key, value));
  const numberField = (key: string, label: string) => (
    <label className="field">
      <span>{label}</span>
      <input
        type="number"
        dir="ltr"
        value={typeof flags[key] === "number" ? String(flags[key]) : ""}
        onChange={(event) => set(key, event.target.value === "" ? null : Number(event.target.value))}
      />
    </label>
  );
  const kvField = (key: string, label: string) => (
    <label className="field">
      <span>{label}</span>
      <select dir="ltr" value={String(flags[key] ?? "f16")} onChange={(event) => set(key, event.target.value)}>
        {KV_TYPES.map((type) => (
          <option key={type} value={type}>
            {type}
          </option>
        ))}
      </select>
    </label>
  );
  const toggle = (key: string, label: string, on: FlagValue = true) => (
    <label className="toggle">
      <input
        type="checkbox"
        checked={flags[key] !== undefined && flags[key] !== false}
        onChange={(event) => set(key, event.target.checked ? on : null)}
      />
      <span>{label}</span>
    </label>
  );

  return (
    <section className="card editor-card" aria-labelledby="editor-title">
      <h2 id="editor-title">{t("models.common")}</h2>
      <div className="field-grid">
        {numberField("-c", t("models.ctx"))}
        {numberField("-ngl", t("models.ngl"))}
        {numberField("-np", t("models.np"))}
        {kvField("--cache-type-k", t("models.kv_k"))}
        {kvField("--cache-type-v", t("models.kv_v"))}
      </div>
      <div className="toggle-row">
        {toggle("-fa", t("models.fa"), "on")}
        {toggle("--metrics", t("models.metrics"))}
        {profile.mmproj ? toggle("--no-mmproj-offload", t("models.mmproj_cpu")) : null}
      </div>

      <h3 className="subhead">{t("models.advanced")}</h3>
      <table className="flag-table">
        <thead>
          <tr>
            <th>{t("models.flag")}</th>
            <th>{t("models.value")}</th>
            <th aria-label={t("models.remove")} />
          </tr>
        </thead>
        <tbody>
          {advanced.map(([key, value]) => (
            <tr key={key}>
              <td>
                <bdi dir="ltr" className="ltr">
                  {key}
                </bdi>
              </td>
              <td>
                <input
                  dir="ltr"
                  value={value === true ? "" : String(value)}
                  placeholder={value === true ? "✓" : undefined}
                  onChange={(event) => set(key, event.target.value === "" ? true : parseValue(event.target.value))}
                />
              </td>
              <td>
                <button type="button" className="button-link" onClick={() => set(key, null)}>
                  {t("models.remove")}
                </button>
              </td>
            </tr>
          ))}
          <tr>
            <td>
              <input dir="ltr" placeholder="--flag" value={newKey} onChange={(event) => setNewKey(event.target.value)} />
            </td>
            <td>
              <input dir="ltr" value={newValue} onChange={(event) => setNewValue(event.target.value)} />
            </td>
            <td>
              <button
                type="button"
                className="button-link"
                disabled={!newKey.startsWith("-")}
                onClick={() => {
                  set(newKey.trim(), newValue === "" ? true : parseValue(newValue));
                  setNewKey("");
                  setNewValue("");
                }}
              >
                {t("models.add_flag")}
              </button>
            </td>
          </tr>
        </tbody>
      </table>

      <h3 className="subhead">{t("models.command")}</h3>
      <pre className="command-preview" dir="ltr">
        {argv.map((part) => (/\s/.test(part) ? `"${part}"` : part)).join(" ")}
      </pre>

      <div className="actions">
        <button type="button" className="button-primary" onClick={() => onSave({ ...profile, flags })}>
          {t("models.save")}
        </button>
      </div>
    </section>
  );
}
