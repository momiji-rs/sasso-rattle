"""Check lexical lookup variants against experiment 19 with indexing enabled."""
from storage_spec import BUILD, check_all

MODES = ("base", "small", "wide", "epoch", "bucket")

if __name__ == "__main__":
    engines = {"base": (BUILD / "positions-spec", "index"),
               **{"binding-" + m: (BUILD / "binding-spec", m) for m in MODES}}
    engines.update({"directory-" + m: (BUILD / "directory-spec", m) for m in ("lazy", "bind", "write", "expand")})
    check_all(engines, "binding")
