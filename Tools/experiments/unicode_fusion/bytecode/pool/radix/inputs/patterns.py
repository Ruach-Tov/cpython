"""Dynamic counts on stock CPython, independent of timings."""
import csv
import dis
import sys
import types
from collections import Counter
from workloads import cases, holdouts, digest, references, schedule

mon = sys.monitoring
tool = mon.PROFILER_ID
ops = {'FORMAT_SIMPLE', 'FORMAT_WITH_SPEC', 'BUILD_STRING'}
counts = Counter()
pairs = Counter()
last = {}


def record(code, offset, op):
    key = (code.co_filename.split('/')[-1], code.co_qualname)
    counts[key, op] += 1
    # Only count consecutive tracked events within the same activation.
    frame = sys._getframe(2)
    prior = last.get(id(frame))
    if prior and prior[0] is code:
        pairs[key, prior[1], op] += 1
    last[id(frame)] = code, op


def start(code, offset, *args):
    last.pop(id(sys._getframe(1)), None)


def instruction(code, offset):
    op = dis.opname[code.co_code[offset]]
    if op in ops:
        record(code, offset, op)
    else:
        return mon.DISABLE


def call(code, offset, func, first):
    if isinstance(func, types.MethodDescriptorType) and func.__objclass__ is str:
        record(code, offset, func.__name__)
    elif type(func) is types.BuiltinFunctionType and type(func.__self__) is str:
        record(code, offset, func.__name__)
    elif func is format or func is str or func is int:
        record(code, offset, func.__name__ if func is not format else 'builtin_format')


def measure(name, n, batch):
    counts.clear()
    pairs.clear()
    last.clear()
    mon.set_events(tool, events)
    try:
        data = batch()
    finally:
        mon.set_events(tool, 0)
    if name != 'schedule':
        assert digest(data) == refs[name], name
    else:
        assert data == [schedule()]
    for ((file, fn), op), count in counts.most_common():
        writer.writerow([name, n, file, fn, op, '', count])
    for ((file, fn), a, b), count in pairs.most_common():
        writer.writerow([name, n, file, fn, a, b, count])


if __name__ == '__main__':
    assert 'WEAVE_PARSE' not in dis.opmap
    refs = references()
    mon.use_tool_id(tool, 'patterns')
    events = 0
    for event, callback in [(mon.events.INSTRUCTION, instruction), (mon.events.CALL, call),
                            (mon.events.PY_START, start), (mon.events.PY_RESUME, start)]:
        mon.register_callback(tool, event, callback)
        events |= event
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['case', 'n', 'file', 'function', 'first', 'second', 'count'])
    for suite in (cases, holdouts):
        for name, n, fn in suite():
            measure(name, n, lambda: [fn(i) for i in range(n)])
            sys.stdout.flush()
    schedule()
    measure('schedule', 1, lambda: [schedule()])
