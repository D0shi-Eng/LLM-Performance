import type { TFunction } from "i18next";

import { PLAN_NAMES, type TweakValue } from "../../lib/tweaks";

/** وصف مقروء لقيمة إعداد في السجل أو البطاقات، حسب نوعه. */
export function describeValue(t: TFunction, tweak: string, value: TweakValue): string {
  if (value === null) return t("center.values.absent");
  if (typeof value === "boolean") return t(value ? "center.values.on" : "center.values.off");
  if (tweak === "gpu_power_limit") return t("center.values.watts", { watts: value });
  if (tweak === "power_plan") {
    const name = PLAN_NAMES[String(value)];
    return name ? t(`center.plans.${name}`) : String(value);
  }
  if (tweak === "process_priority") return t(`center.priority.levels.${value}`);
  if (tweak === "service_startup") return t(`center.services.modes.${value}`);
  return String(value);
}

/** اسم الهدف بلا بادئة النطاق (user:/machine:). */
export function targetName(target: string): string {
  const scope = SCOPES.find((prefix) => target.startsWith(prefix));
  return scope ? target.slice(scope.length) : target;
}

const SCOPES = ["user:", "machine:"];
