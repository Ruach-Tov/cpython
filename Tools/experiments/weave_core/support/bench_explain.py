"""Compare complete fresh-process runs with warm filesystem caches."""
import csv
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

source = Path(__file__).with_name('accountant.py').read_text()
with tempfile.TemporaryDirectory() as folder, open('explain.csv', 'w', newline='') as out:
    writer = csv.writer(out)
    writer.writerow(['n', 'pair', 'plain_ns', 'explain_ns'])
    script = Path(folder) / 'accountant.py'
    for n in (4, 8, 9):
        script.write_text(source.replace('range(8)', f'range({n})'))
        samples = []
        for pair in range(10):
            times = {}
            outputs = []
            for enabled in ((True, False) if pair % 2 else (False, True)):
                flags = ['-X', 'weave=explain'] if enabled else []
                start = time.perf_counter_ns()
                run = subprocess.run([sys.executable, *flags, script],
                                     check=True, capture_output=True)
                times[enabled] = time.perf_counter_ns() - start
                outputs.append(run.stdout)
                if enabled:
                    assert (b'reduced |' if n >= 5 else b'direct enumeration') in run.stderr
            assert outputs[0] == outputs[1]
            if pair:
                writer.writerow([n, pair, times[False], times[True]])
                samples.append((times[False], times[True]))
        for mode, values in zip(('plain', 'explain'), zip(*samples)):
            print(n, mode, *(round(f(values) / 1e6, 2)
                             for f in (statistics.median, min, max)))
