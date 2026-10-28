import ar from "./ar.json";
import en from "./en.json";

function flatKeys(node: unknown, prefix = ""): string[] {
  if (typeof node !== "object" || node === null) return [prefix];
  return Object.entries(node).flatMap(([key, value]) =>
    flatKeys(value, prefix ? `${prefix}.${key}` : key),
  );
}

test("ar and en catalogs have identical keys", () => {
  expect(flatKeys(ar).sort()).toEqual(flatKeys(en).sort());
});

test("no catalog value is empty", () => {
  for (const catalog of [ar, en]) {
    const values = JSON.stringify(catalog).match(/:""/g);
    expect(values).toBeNull();
  }
});
