"""Compare the borrowed matcher against experiment 45 on all pinned SCSS cases."""
from argparse import ArgumentParser
from storage_spec import BUILD, check_all

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    suffix = "timed" if parser.parse_args().timed else "spec"
    check_all({"base": (BUILD / f"prune-stream-{suffix}", "stream"),
               "borrowed": (BUILD / f"coverage-{suffix}", "stream"),
               "names": (BUILD / f"coverage-names-{suffix}", "stream")},
              "coverage" if suffix == "spec" else "coverage-timed")
