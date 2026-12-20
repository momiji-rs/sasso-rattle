"""Compare every SCSS result and error with the experiment 55 Loops build."""
from argparse import ArgumentParser
from chroma_bench import MODES
from storage_spec import BUILD, check_all

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    suffix = "timed" if parser.parse_args().timed else "spec"
    check_all({"base": (BUILD / f"units-loops-{suffix}", "stream"),
               **{m: (BUILD / f"chroma-{m}-{suffix}", "stream") for m in MODES}},
              "chroma" if suffix == "spec" else "chroma-timed")
