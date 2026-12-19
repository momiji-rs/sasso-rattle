// Capture the pinned oracle's diagnostic span separately from Rust's.
const sass = require("../build/dart/node_modules/sass");
const version = sass.info.split("\t")[1];
if (version !== "1.104.1") throw new Error(sass.info);
const errors = process.argv.slice(2).map(path => ["expanded", "compressed"].map(style => {
  try {
    sass.compile(path, {style, logger: sass.Logger.silent});
  } catch (e) {
    return [e.sassMessage, e.span.start.line + 1, e.span.start.column + 1];
  }
  throw new Error("Expected failure on " + path);
}));
process.stdout.write(JSON.stringify({version, errors}));
