"""Compare direct map updates with the experiment 48 cold build."""
from pathlib import Path
from tempfile import TemporaryDirectory
from writeidx_bench import BIN, BUILD, ROOT, save
from segments_maps import capture

if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    drivers = [BUILD / b.name.replace("-run", "-maps") for b in BIN.values()]
    files = [ROOT / "callcost/aliases.scss", ROOT / "callcost/grow.scss",
             ROOT / "callcost/lookups.scss", ROOT / "writeidx/index_guards.scss"]
    with TemporaryDirectory(dir=BUILD) as tmp:
        save("maps", capture(Path(tmp), BIN, drivers, files))
