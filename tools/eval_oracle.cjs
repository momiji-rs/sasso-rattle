// Stream just the library CSS. Keep Dart Sass execution outside all timers.
const fs = require("node:fs");
const sass = require("../build/dart/node_modules/sass");
if (sass.info.split("\t")[1] !== "1.104.1") throw new Error(sass.info);
const data = process.argv.slice(2).map(path => {
  const input = fs.readFileSync(path, "utf8");
  return ["expanded", "compressed"].map(style =>
    sass.compileString(input, {style, logger: sass.Logger.silent}).css
  );
});
process.stdout.write(JSON.stringify(data));
