"""Count dynamic formatting sites separately from timing and allocations."""
from collections import Counter
import csv
import dis
from pathlib import Path
import sys

lab = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(lab))
from measure import digest
from ensemble import development, holdouts

mon = sys.monitoring
tool = mon.PROFILER_ID
ops = ('FORMAT_SIMPLE', 'FORMAT_WITH_SPEC', 'BUILD_STRING', 'WEAVE_FIELD', 'BUILD_WEAVE')
columns = (*ops, 'format', 'join')
counts = Counter()


def instruction(code, offset):
    op = dis.opname[code.co_code[offset]]
    if op not in ops:
        return mon.DISABLE
    counts[op] += 1


def call(code, offset, fn, arg):
    if fn is str.format or fn is str.join:
        counts[fn.__name__] += 1
    elif type(fn) is type(''.join) and isinstance(fn.__self__, str) and fn.__name__ in ('format', 'join'):
        counts[fn.__name__] += 1


expected = {}
for label in ('dev', 'holdout'):
    with (lab.parent / 'data_ensemble' / (label + '-life.csv')).open() as fp:
        expected.update({row['case']: row['sha256'] for row in csv.DictReader(fp)})
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(['case', 'n', *columns])
mon.use_tool_id(tool, 'sites')
mon.register_callback(tool, mon.events.INSTRUCTION, instruction)
mon.register_callback(tool, mon.events.CALL, call)
for iteration in range(2):
    for suite in (development, holdouts):
        for name, n, fn in suite():
            if name.startswith('json_'):
                break
            counts.clear()
            if iteration:
                mon.set_events(tool, mon.events.INSTRUCTION | mon.events.CALL)
            try:
                data = [fn(i) for i in range(n)]
            finally:
                mon.set_events(tool, 0)
            if digest(data) != expected[name]:
                raise ValueError(name)
            if iteration:
                out.writerow([name, n, *[counts[c] for c in columns]])
mon.free_tool_id(tool)
