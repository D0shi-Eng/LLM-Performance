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
  render(<Logs lines={["load_tensors: CUDA0", "srv  update_slots", "CUDA error: out of memory"]} digits="latn" />);
  await userEvent.type(screen.getByRole("searchbox"), "cuda");
  const view = screen.getByTestId("log-view");
  expect(view).toHaveTextContent("load_tensors: CUDA0");
  expect(view).toHaveTextContent("CUDA error: out of memory");
  expect(view).not.toHaveTextContent("update_slots");
});

test("log view stays ltr inside the arabic page", () => {
  render(<Logs lines={["x"]} digits="latn" />);
  expect(screen.getByTestId("log-view")).toHaveAttribute("dir", "ltr");
});

test("empty log shows a placeholder", () => {
  render(<Logs lines={[]} digits="latn" />);
  expect(screen.getByTestId("log-view")).toHaveTextContent(ar.logs.empty);
});
