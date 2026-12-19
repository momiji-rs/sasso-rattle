"""Compare time and high-water RSS of separate fresh processes."""
from output_process import measure_processes
from storage_bench import CASES, ENGINES, STOCK, arguments, inputs

if __name__ == "__main__":
    engines = {"stock": (STOCK, "compile"), **{k: (v, "direct") for k, v in ENGINES.items()}}
    measure_processes(arguments(), inputs(), engines, CASES, "storage")
