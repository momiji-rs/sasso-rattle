"""Compare every SCSS result and error with the experiment 52 Joined build."""
from argparse import ArgumentParser
from branch_bench import MODES
from storage_spec import BUILD, check_all

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    suffix = "timed" if parser.parse_args().timed else "spec"
    check_all({"base": (BUILD / f"chains-joined-{suffix}", "stream"),
               **{m: (BUILD / f"branch-{m}-{suffix}", "stream") for m in MODES}},
              "branch" if suffix == "spec" else "branch-timed")
