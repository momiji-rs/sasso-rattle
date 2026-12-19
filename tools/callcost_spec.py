"""Compare every SCSS result and error with the experiment 48 cold build."""
from argparse import ArgumentParser
from callcost_bench import MODES
from storage_spec import BUILD, check_all

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    suffix = "timed" if parser.parse_args().timed else "spec"
    check_all({"base": (BUILD / f"reads-cold-{suffix}", "stream"),
               **{m: (BUILD / f"callcost-{m}-{suffix}", "stream") for m in MODES}},
              "callcost" if suffix == "spec" else "callcost-timed")
