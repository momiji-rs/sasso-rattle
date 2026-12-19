"""Longer paired run of the local-only control after the differential suite."""
from module_bench import BIN, PREVIOUS, WORK, arguments, measure

if __name__ == "__main__":
    args = arguments()
    path = WORK / "local.scss"
    if not path.is_file():
        raise SystemExit("Run make test-modules to generate and verify the fixture first")
    comparisons = [("local", "local", (PREVIOUS, "warm"), (BIN, "warm"))]
    measure(args, {"local": path}, comparisons, f"modules-control-{args.cpu}.json")
