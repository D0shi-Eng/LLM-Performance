import { validThresholds } from "./Settings";

test("warning must be below stop", () => {
  expect(validThresholds(75, 80)).toBe(true);
  expect(validThresholds(80, 80)).toBe(false);
});

test("stop must stay within 60..85", () => {
  expect(validThresholds(50, 59)).toBe(false);
  expect(validThresholds(80, 86)).toBe(false);
  expect(validThresholds(80, 85)).toBe(true);
});

test("thresholds must be whole degrees", () => {
  expect(validThresholds(74.5, 80)).toBe(false);
});
