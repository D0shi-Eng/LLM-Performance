import { formatNumber } from "./format";

test("arabic uses latin digits with grouping", () => {
  expect(formatNumber(1234.5, "ar", 1)).toBe("1,234.5");
});

test("never produces arabic-indic digits", () => {
  expect(formatNumber(1234567890, "ar")).not.toMatch(/[٠-٩]/);
});

test("english default", () => {
  expect(formatNumber(40, "en", 1)).toBe("40.0");
});
