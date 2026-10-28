import { chartHeight } from "./chartSize";

test("chart height follows the viewport within bounds", () => {
  expect(chartHeight(600)).toBe(220);
  expect(chartHeight(1080)).toBe(367);
  expect(chartHeight(2160)).toBe(520);
});
