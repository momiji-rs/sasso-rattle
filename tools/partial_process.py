"""Measure independent binaries including startup. Small CSS cannot block the RSS pipe."""
from output_process import measure_processes
from partial_bench import BIN, BUILD, PREVIOUS, arguments, inputs

if __name__ == "__main__":
    engines = {"stock": (BUILD / "framework-stock", "compile"), "previous": (PREVIOUS, "direct"),
               **{m: (BIN, m) for m in ("base", "all", "adaptive")}}
    measure_processes(arguments(), inputs(), engines,
                      ("bootstrap", "bulma", "fontawesome", "large", "units"), "partial")
