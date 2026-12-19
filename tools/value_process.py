"""Measure elapsed time and high-water RSS with one full compile per process."""
from template_process import measure_processes
from value_bench import BASE, ENGINES, STOCK, arguments, fixtures

if __name__ == "__main__":
    args = arguments()
    measure_processes(args, fixtures(), {"stock": STOCK, "base": BASE, **ENGINES}, "value")
