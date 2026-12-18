"""Time the guarded plan using the interpreter’s quiet mode."""
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns


def invoke(script, enabled):
    flags = ['-X', 'weave=on'] if enabled else []
    return subprocess.run([sys.executable, *flags, script], check=True, capture_output=True)


def report(n, mode, samples):
    plain, reduced = map(median, zip(*samples))
    print(n, mode, plain, reduced, plain / reduced)


def measure(directory, n):
    source = Path(__file__).with_name('accountant.py').read_text().split('    print(')[0]
    base = source.replace('range(8)', f'range({n})')
    expected = 100*n + n*n - 1
    script = directory / 'accountant.py'
    script.write_text(base + f'    assert expected_cost(costs) == {expected}\n')
    samples = []
    for i in range(16):
        times = {}
        for enabled in (i % 2, 1 - i % 2):
            start = perf_counter_ns()
            proc = invoke(script, enabled)
            times[enabled] = perf_counter_ns() - start
            assert not proc.stdout and not proc.stderr
        if i:
            samples.append((times[0], times[1]))
    report(n, 'process_ns', samples)

    script.write_text(base + f"""
    import time, sys
    fast = 'weave' in sys._xoptions
    assert ('_@weave:6' in globals()) == fast
    assert expected_cost(costs) == {expected}
    loops = 4000 if {n} == 4 else 500 if fast else 1
    for _ in range(5):
        start = time.perf_counter_ns()
        for j in range(loops):
            value = expected_cost(costs)
        elapsed = time.perf_counter_ns() - start
        assert value == {expected}
        print(elapsed / loops)
""")
    samples = []
    for i in range(3):
        batches = {}
        for enabled in (i % 2, 1 - i % 2):
            proc = invoke(script, enabled)
            assert not proc.stderr
            batches[enabled] = list(map(float, proc.stdout.split()))
        samples.extend(zip(batches[0], batches[1]))
    report(n, 'call_ns', samples)


if __name__ == '__main__':
    with TemporaryDirectory() as folder:
        directory = Path(folder)
        for n in (4, 8, 9):
            measure(directory, n)
