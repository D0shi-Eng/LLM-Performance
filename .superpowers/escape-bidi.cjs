// يستبدل علامات الاتجاه غير المرئية بسلاسل هروب مقروءة داخل ملفات المصدر
const fs = require("fs");
const backslash = String.fromCharCode(92);
for (const file of process.argv.slice(2)) {
  let text = fs.readFileSync(file, "utf8");
  for (const cp of [0x2066, 0x2067, 0x2068, 0x2069]) {
    text = text.split(String.fromCodePoint(cp)).join(backslash + "u" + cp.toString(16));
  }
  fs.writeFileSync(file, text);
}
