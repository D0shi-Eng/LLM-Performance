import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import ar from "../i18n/ar.json";
import { initI18n } from "../i18n";
import type { Profile } from "../lib/control";
import { applyLanguage } from "../lib/language";
import { ProfileEditor } from "./ProfileEditor";

const profile: Profile = {
  id: "bonsai2-27b",
  version: 1,
  binary: "llama-server.exe",
  model: "D:\\models\\bonsai.gguf",
  mmproj: null,
  host: "127.0.0.1",
  port: 8090,
  load_timeout_s: 180,
  flags: { "-c": 16384, "--cache-type-k": "q4_0", "--alias": "bonsai-2-27b" },
  argv: [],
};

beforeEach(async () => {
  await initI18n("ar");
  applyLanguage("ar");
});

test("editing context updates the command preview", async () => {
  const { container } = render(<ProfileEditor profile={profile} onSave={() => undefined} />);
  const ctx = screen.getByLabelText(ar.models.ctx);
  await userEvent.clear(ctx);
  await userEvent.type(ctx, "32768");
  const preview = container.querySelector(".command-preview")!;
  expect(preview).toHaveAttribute("dir", "ltr");
  expect(preview.textContent).toContain("-c 32768");
});

test("save sends edited flags and keeps unknown options", async () => {
  const onSave = vi.fn();
  render(<ProfileEditor profile={profile} onSave={onSave} />);
  await userEvent.selectOptions(screen.getByLabelText(ar.models.kv_k), "q8_0");
  await userEvent.click(screen.getByLabelText(ar.models.metrics));
  await userEvent.click(screen.getByRole("button", { name: ar.models.save }));
  const saved = onSave.mock.calls[0][0] as Profile;
  expect(saved.flags["--cache-type-k"]).toBe("q8_0");
  expect(saved.flags["--metrics"]).toBe(true);
  expect(saved.flags["--alias"]).toBe("bonsai-2-27b");
});

test("unknown options appear in the advanced table", () => {
  render(<ProfileEditor profile={profile} onSave={() => undefined} />);
  expect(screen.getByText("--alias")).toBeInTheDocument();
});
