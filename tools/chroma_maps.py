"""Compare the color caches with the experiment 55 Loops build."""
from pathlib import Path
from tempfile import TemporaryDirectory
from chroma_bench import BIN, BUILD, ROOT, save
from segments_maps import capture

if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    drivers = [BUILD / b.name.replace("-run", "-maps") for b in BIN.values()]
    files = [ROOT / f"chroma/{name}.scss" for name in ("rebind_color", "color_effects")]
    with TemporaryDirectory(dir=BUILD) as tmp:
        save("maps", capture(Path(tmp), BIN, drivers, files))
