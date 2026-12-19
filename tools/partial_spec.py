"""Check the same SCSS population and overflow exceptions as experiment 17."""
from storage_spec import BUILD, check_all

RECIPES = ("base", "module", "global", "both", "reuse")
MODES = ("base", "literal", "binary", "calls", "all", "adaptive")

if __name__ == "__main__":
    engines = {"base": (BUILD / "storage-freeze-spec", "direct"),
               **{"partial-" + mode: (BUILD / "partial-spec", mode) for mode in MODES}}
    engines.update({"recipe-" + mode: (BUILD / "recipe-spec", mode) for mode in RECIPES})
    check_all(engines, "partial")
