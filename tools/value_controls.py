"""Controls for the exceptional variants moved behind pointers."""
from template_matrix import exercise
from pathlib import Path
import tempfile

from value_bench import BASE, BUILD, ENGINES, ROOT, arguments, check, measure, timed

if __name__ == "__main__":
    args = arguments()
    if not __debug__:
        raise SystemExit("Run with assertions")
    paths = {"indirect": ROOT / "values/indirect.scss", "value_guards": ROOT / "values/guards.scss"}
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        exercise(Path(tmp), {"base": BASE, **ENGINES})
    check(paths, "value-controls")
    if args.bench:
        comparisons = [(k, "indirect", (BASE, "compile"), (v, "compile")) for k, v in ENGINES.items()]
        measure(args, paths, comparisons, f"value-indirect-{args.cpu}.json", timed)
