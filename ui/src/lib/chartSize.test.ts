import { MIN_PLOT_HEIGHT, plotHeight } from "./chartSize";

test("plot fills its card minus the legend", () => {
  expect(plotHeight(434)).toBe(400);
});

test("plot never collapses below a readable height", () => {
  expect(plotHeight(50)).toBe(MIN_PLOT_HEIGHT);
});
