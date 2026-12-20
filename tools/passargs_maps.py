"""Compare borrowed helper arguments with the experiment 48 cold build."""
from pathlib import Path
from tempfile import TemporaryDirectory
from passargs_bench import BIN, BUILD, ROOT, save
from segments_maps import capture

if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    drivers = [BUILD / b.name.replace("-run", "-maps") for b in BIN.values()]
    files = [ROOT / "passargs/arity.scss", ROOT / "passargs/members.scss"]
    with TemporaryDirectory(dir=BUILD) as tmp:
        save("maps", capture(Path(tmp), BIN, drivers, files))
