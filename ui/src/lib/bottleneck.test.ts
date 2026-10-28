import { recentBottleneck } from "./bottleneck";
import type { Sample } from "./telemetry";

const withBottleneck = (bottleneck: string | null) =>
  ({ gpu: bottleneck === undefined ? null : { bottleneck } }) as unknown as Sample;

test("keeps a bottleneck seen within the last five samples", () => {
  const samples = ["sw_power_cap", null, "sw_power_cap", null, null].map(withBottleneck);
  expect(recentBottleneck(samples)).toBe("sw_power_cap");
});

test("clears once the window has no bottleneck", () => {
  const samples = ["sw_power_cap", null, null, null, null, null].map(withBottleneck);
  expect(recentBottleneck(samples)).toBeNull();
});

test("picks the most frequent reason in the window", () => {
  const samples = ["hw_thermal", "sw_power_cap", "sw_power_cap", null, null].map(withBottleneck);
  expect(recentBottleneck(samples)).toBe("sw_power_cap");
});

test("ignores samples without gpu", () => {
  expect(recentBottleneck([{ gpu: null } as unknown as Sample])).toBeNull();
});
