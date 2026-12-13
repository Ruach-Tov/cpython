"""Demonstrate the elimination on the full CLI independently of the timers."""
from collections import Counter
from pathlib import Path
import sys
import adapter

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'inputs'))
from workloads import schedule

outputs = []
for enabled in (False, True):
    m = adapter.variant(enabled)
    sys.modules['tabulate'] = m
    log = Counter()
    def trace(frame, event, arg):
        if event == 'call':
            if frame.f_code is m._to_str.__code__:
                log['convert'] += 1
                log['float'] += type(frame.f_locals['s']) is float
            elif frame.f_code is m._format.__code__:
                log['display'] += 1
    sys.setprofile(trace)
    try:
        outputs.append(schedule())
    finally:
        sys.setprofile(None)
    print(enabled, log)
    assert log['display'] == 1805
    assert log['convert'] == (0 if enabled else 1809)
    assert log['float'] == (0 if enabled else 1443)
assert outputs[0] == outputs[1]
