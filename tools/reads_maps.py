"""Compare source maps of variable references and mixed interpolation values."""
from pathlib import Path
from tempfile import TemporaryDirectory
from reads_bench import BIN, BUILD, ROOT, save
from segments_maps import capture

if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    drivers = [BUILD / b.name.replace("-run", "-maps") for b in BIN.values()]
    files = [ROOT / "reads/bindings.scss", ROOT / "splice/raw.scss", ROOT / "splice/values.scss"]
    with TemporaryDirectory(dir=BUILD) as tmp:
        save("maps", capture(Path(tmp), BIN, drivers, files))
