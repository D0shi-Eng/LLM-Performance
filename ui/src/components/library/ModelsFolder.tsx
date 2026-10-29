import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { apiFetch } from "../../lib/api";
import { errorOf } from "../../lib/control";

/** مجلد تنزيل النماذج؛ فارغ = المجلد الافتراضي في مجلد المستخدم. */
export function ModelsFolder() {
  const { t } = useTranslation();
  const [folder, setFolder] = useState("");
  const [saved, setSaved] = useState(false);
  const [problem, setProblem] = useState<{ key: string; params: Record<string, unknown> } | null>(null);

  useEffect(() => {
    apiFetch<{ models_dir: string }>("/api/settings")
      .then((settings) => setFolder(settings.models_dir ?? ""))
      .catch(() => undefined);
  }, []);

  const save = async () => {
    setSaved(false);
    setProblem(null);
    try {
      await apiFetch("/api/settings", { method: "PUT", body: JSON.stringify({ models_dir: folder.trim() }) });
      setSaved(true);
    } catch (error) {
      setProblem(errorOf(error));
    }
  };

  return (
    <form
      className="actions models-folder"
      onSubmit={(event) => {
        event.preventDefault();
        void save();
      }}
    >
      <label className="field">
        <span>{t("library.folder")}</span>
        <input
          dir="ltr"
          value={folder}
          maxLength={260}
          placeholder={t("library.folder_default")}
          onChange={(event) => setFolder(event.target.value)}
        />
      </label>
      <button type="submit" className="button-secondary">
        {t("library.folder_save")}
      </button>
      {saved ? <span className="muted">{t("library.folder_saved")}</span> : null}
      {problem ? <span className="alert alert-error">{t(problem.key, problem.params)}</span> : null}
    </form>
  );
}
