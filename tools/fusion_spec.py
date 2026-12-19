"""Check expression fusion against experiment 23 using two compilation profiles."""
from argparse import ArgumentParser
from storage_spec import BUILD, check_all

MODES = ("base", "leaf", "type", "predicate", "channel", "pair", "product", "tests", "all")

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true", help="compare the endpoints with benchmark flags")
    if parser.parse_args().timed:
        check_all({"base": (BUILD / "early-timed-spec", "forward"),
                   "disabled": (BUILD / "fusion-timed-spec", "base"),
                   "enabled": (BUILD / "fusion-timed-spec", "all")}, "fusion-timed")
    else:
        check_all({"base": (BUILD / "early-spec", "forward"),
                   **{"fusion-" + m: (BUILD / "fusion-spec", m) for m in MODES}}, "fusion")
