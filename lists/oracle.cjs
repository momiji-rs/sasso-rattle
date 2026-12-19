// Compare VLQ mappings independently of source URL conventions.
const sass = require("../build/dart/node_modules/sass");
const version = sass.info.split("\t")[1];
if (version !== "1.104.1") throw new Error(sass.info);
const [failure, ...paths] = process.argv.slice(2);
const styles = ["expanded", "compressed"];
const errors = styles.map(style => {
  try {
    sass.compile(failure, {style});
  } catch (error) {
    return [error.sassMessage, error.span.start.line + 1, error.span.start.column + 1];
  }
  throw new Error("Expected missing target");
});
const mappings = paths.map(path => styles.map(style =>
  sass.compile(path, {style, sourceMap: true, logger: sass.Logger.silent}).sourceMap.mappings
));
process.stdout.write(JSON.stringify({version, errors, mappings}));
