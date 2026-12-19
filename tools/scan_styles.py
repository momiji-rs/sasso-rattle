"""Compare the best scan with experiment 30 in both serialization modes."""
import os
from scan_bench import BIN, BUILD, arguments, inputs, measure, timed


def cases():
    for name in ("bootstrap", "bulma"):
        for style, suffix in (("expanded", ""), ("compressed", "-c")):
            yield style, name, (BUILD / "pathmemo-run", "bounded" + suffix), (BIN, "rows" + suffix)


if __name__ == "__main__":
    args = arguments()
    workloads = list(cases())
    confirm = os.getenv("SCAN_CONFIRM") == "1"
    if confirm:
        workloads.reverse()
    measure(args, inputs(), workloads, "scan-styles-confirm.json" if confirm else "scan-styles.json", timed)
