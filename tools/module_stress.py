"""Mix color lookups and changing function arguments in one Linux watch process."""
import json
from pathlib import Path
import tempfile

from module_bench import BIN, BUILD, COUNT, REFERENCE, compare, inputs, run, watch
from rule_stress import memory


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        # Keep the import depth identical to that of the benchmark inputs.
        root = Path(tmp)
        base = inputs()["small-call"][0].read_text()
        entries = []
        for i, color in enumerate(["blue", "green", "red", "yellow", "purple"] * 2):
            path = root / f"input{i}.scss"
            source = base.replace("vendor.$blue", "vendor.$" + color)
            path.write_text(source.replace("powerNumber(3, 2)", f"powerNumber({i + 3}, 2)"))
            entries.append((path, run(REFERENCE, path, "compile")[0]))
        assert len({css for _, css in entries}) == len(entries)
        first, initial = entries[0]
        with watch(first, "", BIN) as (update, pid):
            compare(first, "fill", initial, update(first, (1, COUNT, 0)))
            samples = [memory(pid, 0)]
            for edit in range(1, 601):
                path, expected = entries[edit % len(entries)]
                compare(path, "changed exports", expected, update(path, (0, 100, 0)))
                if edit == 10 or edit % 60 == 0:
                    samples.append(memory(pid, edit))
        (BUILD / "modules-memory.json").write_text(json.dumps(samples, indent=2) + "\n")
        print("Verified 600 simultaneous color and function edits without rebuilding Bulma.")
