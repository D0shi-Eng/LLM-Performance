import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import ar from "../i18n/ar.json";
import { initI18n } from "../i18n";
import { applyLanguage } from "../lib/language";
import { Logs } from "./Logs";

beforeEach(async () => {
  await initI18n("ar");
  applyLanguage("ar");
});

test("filter narrows lines case-insensitively", async () => {
  render(<Logs lines={["load_tensors: CUDA0", "srv  update_slots", "CUDA error: out of memory"]} appLines={[]} external={false} />);
  await userEvent.type(screen.getByRole("searchbox"), "cuda");
  const view = screen.getByTestId("log-view");
  expect(view).toHaveTextContent("load_tensors: CUDA0");
  expect(view).toHaveTextContent("CUDA error: out of memory");
  expect(view).not.toHaveTextContent("update_slots");
});

test("log view stays ltr inside the arabic page", () => {
  render(<Logs lines={["x"]} appLines={[]} external={false} />);
  expect(screen.getByTestId("log-view")).toHaveAttribute("dir", "ltr");
});

test("external server explains why server output is empty", () => {
  render(<Logs lines={[]} appLines={[]} external />);
  expect(screen.getByRole("note")).toHaveTextContent(ar.logs.external_note.slice(0, 20));
});

test("activity tab shows tool events", async () => {
  render(<Logs lines={[]} appLines={["10:00:00 INFO    Port scan: 18 listening ports"]} external />);
  await userEvent.click(screen.getByRole("tab", { name: ar.logs.tab_app }));
  expect(screen.getByTestId("log-view")).toHaveTextContent("Port scan: 18 listening ports");
  expect(screen.queryByRole("note")).toBeNull();
});
