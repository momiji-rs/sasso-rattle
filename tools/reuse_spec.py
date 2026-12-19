"""Compare each last-value cache with the unmodified experiment 20 driver."""
from storage_spec import BUILD, check_all

MODES = ("base", "small", "dynamic", "recent", "channel", "all")

if __name__ == "__main__":
    engines = {"base": (BUILD / "directory-spec", "expand"),
               **{"reuse-" + m: (BUILD / "reuse-spec", m) for m in MODES}}
    check_all(engines, "reuse")
