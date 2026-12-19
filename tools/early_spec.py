"""Compare qualified call modes against experiment 22 on the pinned SCSS suite."""
from storage_spec import BUILD, check_all

MODES = ("base", "single", "builtin", "bound", "inline", "forward")

if __name__ == "__main__":
    check_all({"base": (BUILD / "reuse-spec", "all"),
               **{"early-" + m: (BUILD / "early-spec", m) for m in MODES}}, "early")
