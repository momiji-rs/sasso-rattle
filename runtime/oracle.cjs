const sass = require("../build/dart/node_modules/sass");
if (sass.info.split("\t")[1] !== "1.104.1") throw new Error(sass.info);
process.stdout.write(JSON.stringify(process.argv.slice(2).map(path =>
  ["expanded", "compressed"].map(style =>
    sass.compile(path, {style, logger: sass.Logger.silent}).css
  )
)));
