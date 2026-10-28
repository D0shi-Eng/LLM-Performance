import type { Gpu, Sample } from "./telemetry";

export type Bottleneck = NonNullable<Gpu["bottleneck"]>;

/** نافذة التثبيت بالعيّنات (≈ 5 ثوانٍ): تمنع وميض الشريط حين يتأرجح الكرت عند حد الطاقة. */
export const BOTTLENECK_WINDOW = 5;

/** السبب الأكثر تكرارًا في آخر العيّنات، أو null إن خلت النافذة من أي اختناق. */
export function recentBottleneck(samples: Sample[], window = BOTTLENECK_WINDOW): Bottleneck | null {
  const counts = new Map<Bottleneck, number>();
  for (const sample of samples.slice(-window)) {
    const reason = sample.gpu?.bottleneck;
    if (reason) counts.set(reason, (counts.get(reason) ?? 0) + 1);
  }
  let best: Bottleneck | null = null;
  let bestCount = 0;
  for (const [reason, count] of counts) {
    if (count > bestCount) {
      best = reason;
      bestCount = count;
    }
  }
  return best;
}
