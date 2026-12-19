"""Verify CSS, source map mappings and late errors with the borrowed matcher."""
from pathlib import Path
from tempfile import TemporaryDirectory

from coverage_bench import BIN, BUILD, ROOT, save
from prune_maps import matrix
from segments_maps import capture


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    drivers = [BUILD / b.name.replace("-run", "-maps") for b in BIN.values()]
    with TemporaryDirectory(dir=BUILD) as tmp:
        path = Path(tmp) / "axes.scss"
        source, n = matrix()
        path.write_text(source)
        extra = [ROOT / "coverage/parents.scss", ROOT / "prune/product.scss", ROOT / "prune/flags.scss", path]
        report = capture(Path(tmp), BIN, drivers, extra)
        report["axes"] = n
        save("maps", report)
