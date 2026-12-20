"""Count allocation requests in separate builds for each measured input."""
from adaptive_bench import BIN, BUILD, CASES, STOCK, inputs, observation, run, save
from audit_inputs import unpack

if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    cases = {}
    for name, path in inputs().items():
        if name not in CASES:
            continue
        for style, suffix in (("expanded", ""), ("compressed", "-c")):
            reference = run(STOCK, path, "compile" + suffix)
            records = cases.setdefault(name, {})[style] = {}
            for key, binary in BIN.items():
                meter = BUILD / binary.name.replace("-run", "-meter")
                line, = observation(meter, path, "stream" + suffix, reference, b"TRAFFIC ")
                record = unpack(line)
                records[key] = dict(total=record["total"], calls=record["calls"])
            print(name, style, [r["total"]["bytes"] for r in records.values()])
    save("traffic", cases)
