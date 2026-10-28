import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { NumberField } from "./NumberField";

test("shows the initial value as text", () => {
  render(<NumberField label="Repeats" value={5} onChange={() => undefined} />);
  expect(screen.getByLabelText("Repeats")).toHaveValue("5");
});

test("strips non-digits and reports numbers", async () => {
  const onChange = vi.fn();
  render(<NumberField label="Repeats" value={null} optional onChange={onChange} />);
  await userEvent.type(screen.getByLabelText("Repeats"), "1a2");
  expect(screen.getByLabelText("Repeats")).toHaveValue("12");
  expect(onChange).toHaveBeenLastCalledWith(12);
});

test("marks out-of-range values invalid", async () => {
  render(<NumberField label="Repeats" value={50} max={20} onChange={() => undefined} />);
  expect(screen.getByLabelText("Repeats")).toHaveAttribute("aria-invalid", "true");
});

test("empty optional field reports null", async () => {
  const onChange = vi.fn();
  render(<NumberField label="Context" value={4096} optional onChange={onChange} />);
  await userEvent.clear(screen.getByLabelText("Context"));
  expect(onChange).toHaveBeenLastCalledWith(null);
});
