"""Run with ./python -I after build_unified.sh. Times exclude diagnostics."""
from pathlib import Path
from statistics import median, quantiles
import subprocess
import sys
import tempfile
from time import perf_counter_ns
from timeit import repeat
import tracemalloc


def startup(script):
    samples = [[], []]
    for i in range(66):
        for mode in (i % 2, 1 - i % 2):
            flags = ["-X", "weave=on"] if mode else []
            command = [sys.executable, "-I", "-B", *flags, script]
            start = perf_counter_ns()
            subprocess.run(command, check=True)
            if i >= 4:
                samples[mode].append((perf_counter_ns() - start) / 1e6)
    delta = [b - a for a, b in zip(*samples)]
    print("idle ms off/on", *map(median, samples),
          "paired delta quartiles", quantiles(delta, n=4))


def measure(fn):
    tracemalloc.start()
    result = fn()
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return result, (current, peak)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp, "idle.py")
        script.write_text("import sys\nassert '_weave.core' not in sys.modules\n"
                          "assert '_weave_core' not in sys.modules\n")
        startup(script)

    def load():
        from _weave import core
        return core

    core, memory = measure(load)
    print("facade traced bytes current/peak", memory)
    total, memory = measure(lambda: core.compile("q*p").bind("dict", "sum"))
    print("first record binding traced bytes current/peak", memory)
    rows = [{"q": i, "p": i % 17} for i in range(1024)]
    reference = lambda: sum(r["q"] * r["p"] for r in rows)
    bound = lambda: total(rows)
    if total.native(rows) != reference() or bound() != reference():
        raise RuntimeError("mismatch")
    for name, fn in (("Python", reference), ("Core", bound)):
        print(name, "warm us", median(repeat(fn, number=500, repeat=11)) * 2000,
              "traced bytes current/peak", measure(fn)[1])
