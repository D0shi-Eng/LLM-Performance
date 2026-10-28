import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import ar from "../i18n/ar.json";
import { initI18n } from "../i18n";
import type { ServerSnapshot } from "../lib/control";
import { applyLanguage } from "../lib/language";
import { BenchRunPanel } from "./BenchRunPanel";

const snapshot = (state: ServerSnapshot["state"]): ServerSnapshot => ({
  state,
  profile_id: "bonsai2-27b",
  version: 1,
  pid: 42,
  error_code: null,
  error_params: {},
  log_tail: [],
});

beforeEach(async () => {
  await initI18n("ar");
  applyLanguage("ar");
});

const targetSelect = () => screen.getByRole("combobox", { name: ar.lab.target });

// مراجعة M6: الهدف كان يُحسب مرة عند التركيب فيبقى "الخارجي" بعد جاهزية الخادم المُدار
test("default target follows the managed server once it becomes ready", () => {
  const { rerender } = render(<BenchRunPanel progress={null} snapshot={null} />);
  expect(targetSelect()).toHaveValue("external");
  rerender(<BenchRunPanel progress={null} snapshot={snapshot("ready")} />);
  expect(targetSelect()).toHaveValue("owned");
  rerender(<BenchRunPanel progress={null} snapshot={snapshot("stopped")} />);
  expect(targetSelect()).toHaveValue("external");
});

test("a target the user picked is never overridden", async () => {
  const { rerender } = render(<BenchRunPanel progress={null} snapshot={snapshot("ready")} />);
  await userEvent.selectOptions(targetSelect(), "external");
  rerender(<BenchRunPanel progress={null} snapshot={snapshot("stopped")} />);
  rerender(<BenchRunPanel progress={null} snapshot={snapshot("ready")} />);
  expect(targetSelect()).toHaveValue("external");
});
