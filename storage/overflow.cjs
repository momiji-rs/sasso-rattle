const sass = require("../build/dart/node_modules/sass");
const version = sass.info.split("\t")[1];
if (version !== "1.104.1") throw new Error(sass.info);
const cases = JSON.parse(require("fs").readFileSync(0, "utf8"));
const results = {};
for (const [name, source] of Object.entries(cases)) {
  results[name] = {};
  for (const style of ["expanded", "compressed"]) {
    try {
      const css = sass.compileString(source, {style, logger: sass.Logger.silent}).css;
      results[name][style] = {cssBytes: Buffer.byteLength(css)};
    } catch (error) {
      results[name][style] = {error: String(error).split("\n")[0]};
    }
  }
}
process.stdout.write(JSON.stringify({version, results}));
