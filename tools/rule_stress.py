"""Long-lived mixed edit checks and Linux process memory samples, outside timing."""
import json
from pathlib import Path

from rule_bench import BUILD, COUNT, REFERENCE, compare, inputs, run, watch


def memory(pid, edits):
    status = Path(f"/proc/{pid}/status").read_text().splitlines()
    sample = {"edits": edits}
    for label in ("VmRSS", "VmHWM"):
        _, value, unit = next(s.split() for s in status if s.startswith(label + ":"))
        assert unit == "kB"
        sample[label + "_KiB"] = int(value)
    return sample


if __name__ == "__main__":
    files = inputs()
    first = next(iter(files.values()))[0]
    base = run(REFERENCE, first, "compile")[0]
    expected = {name: run(REFERENCE, edit, "compile")[0] for name, (_, edit, _) in files.items()}
    with watch(first, "") as (update, pid):
        compare(first, "initial", base, update(first, (1, COUNT, 0)))
        samples = [memory(pid, 0)]
        edits = 0
        for cycle in range(50):
            for name, (path, edited, counts) in files.items():
                compare(edited, "edit", expected[name], update(edited, counts))
                compare(path, "revert", base, update(path, counts))
                edits += 2
            if cycle == 0 or (cycle + 1) % 5 == 0:
                samples.append(memory(pid, edits))
    print(f"Checked {edits} edits and reversions against stock CSS in one process.")
    (BUILD / "rules-memory.json").write_text(json.dumps(samples, indent=2) + "\n")
