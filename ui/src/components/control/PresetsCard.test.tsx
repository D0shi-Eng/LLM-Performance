import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import ar from "../../i18n/ar.json";
import { initI18n } from "../../i18n";
import { applyLanguage } from "../../lib/language";
import { activeBatches, type Preset } from "../../lib/presets";
import type { Change } from "../../lib/tweaks";
import { PresetsCard } from "./PresetsCard";

const PRESETS: Preset[] = [
  {
    id: "gaming",
    items: [
      {
        tweak: "game_mode",
        target: "",
        value: true,
        current: false,
        needs_admin: false,
        will_change: true,
        error: null,
      },
      {
        tweak: "power_throttling",
        target: "",
        value: false,
        current: true,
        needs_admin: true,
        will_change: true,
        error: null,
      },
    ],
  },
  { id: "ai", items: [] },
];

beforeEach(async () => {
  await initI18n("ar");
  applyLanguage("ar");
});

test("apply sends the preset and undo uses the active batch", async () => {
  const onApply = vi.fn();
  const onUndo = vi.fn();
  render(
    <PresetsCard
      presets={PRESETS}
      active={{ gaming: "gaming-ab12" }}
      helperRunning={false}
      busy={false}
      onApply={onApply}
      onUndo={onUndo}
    />,
  );
  expect(screen.getByText(ar.center.presets.needs_helper.replace("{{count}}", "1"))).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: ar.center.presets.apply }));
  expect(onApply).toHaveBeenCalledWith("gaming");
  await userEvent.click(screen.getByRole("button", { name: ar.center.presets.undo }));
  expect(onUndo).toHaveBeenCalledWith("gaming-ab12");
  // نمط بلا تغييرات متبقية: الزر يقول إنه مطبّق ولا يعمل
  expect(screen.getByRole("button", { name: ar.center.presets.already })).toBeDisabled();
});

test("active batch is the newest batch that still has applied changes", () => {
  const change = (id: number, batch: string | null, status: Change["status"] = "applied"): Change => ({
    id,
    tweak: "game_mode",
    target: "",
    before: false,
    after: true,
    at: id,
    status,
    reverted_at: null,
    error: null,
    batch,
  });
  const history = [change(1, "gaming-a"), change(2, "gaming-b", "reverted"), change(3, null), change(4, "privacy-c")];
  expect(activeBatches(history)).toEqual({ gaming: "gaming-a", privacy: "privacy-c" });
});
