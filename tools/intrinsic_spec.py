"""Compare every intrinsic mode with the independent experiment 18 driver."""
from storage_spec import BUILD, check_all

MODES = ("base", "dispatch", "bind", "names", "ratio", "keys", "all")

if __name__ == "__main__":
    engines = {"base": (BUILD / "recipe-spec", "reuse"),
               **{"intrinsic-" + mode: (BUILD / "intrinsic-spec", mode) for mode in MODES}}
    engines.update({"positions-" + m: (BUILD / "positions-spec", m) for m in ("scan", "index")})
    check_all(engines, "intrinsic")
