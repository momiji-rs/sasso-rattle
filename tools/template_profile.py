"""Linux user-cycle samples on a complete compilation with fresh state."""
import json

from frameworks import PROJECTS, MODULES
from runtime_profile import profile
from template_bench import BUILD, ENGINES, HYBRID

if __name__ == "__main__":
    for label, binary in (("hybrid", HYBRID), ("plan", ENGINES["plan"])):
        report = {}
        for name, (pkg, _, entry) in PROJECTS.items():
            iterations = {"bootstrap": 20, "bulma": 12, "fontawesome": 140}[name]
            report[name] = profile(binary, MODULES / pkg / entry, iterations)
        (BUILD / f"template-profile-{label}.json").write_text(json.dumps(report, indent=2) + "\n")
