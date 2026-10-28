import { formatNumber } from "./format";

test("arabic locale with latin digits", () => {
  expect(formatNumber(1234.5, "ar", "latn", 1)).toBe("1,234.5");
});

test("arabic-indic digits", () => {
  expect(formatNumber(12, "ar", "arab")).toBe("١٢");
});

test("english default", () => {
  expect(formatNumber(40, "en", "latn", 1)).toBe("40.0");
});
