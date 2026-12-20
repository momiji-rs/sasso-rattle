"""Attribute samples exclusively to callable setup, argument binding or teardown."""
import os
from audit_stacks import PERIOD, sample
from chains_bench import BUILD, STOCK, arguments, inputs, run, save

if __name__ == "__main__":
    args = arguments()
    os.sched_setaffinity(0, {args.cpu})
    paths = inputs()
    cases = {}
    steps = ("enter_callable", "bind_evaled_into_scope", "leave_callable")
    for name, n in (("bootstrap", 40), ("bulma", 24), ("outer_calls", 120)):
        path = paths[name]
        css, _ = run(STOCK, path, "compile")
        row = sample(BUILD / "chains-stack", "stream", path, n, css, split=("bindings", steps))
        assert sum(row["sections"].values()) == row["exclusive"]["bindings"]
        cases[name] = row
        print(name, row["rooted"], row["sections"], flush=True)
    save(f"profile-{args.cpu}", dict(cpu=args.cpu, period=PERIOD, event="cycles:u", cases=cases))
