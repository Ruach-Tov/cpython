import ctypes
import json
import official_dumps as b
import reuse

reuse.prepared = reuse.load('./counted.so')
reuse.modules['direct'] = reuse.modules['reuse'] = reuse.prepared
count = ctypes.c_ulong.in_dll(ctypes.CDLL('./counted.so'), 'weave_constructor_calls')
reuse.select('reuse')
assert count.value == 1
print('case,serializations,direct,reuse')
for case in [*b.CASES, 'custom', 'fallback']:
    n = 1000
    if case in b.CASES:
        obj, n = getattr(b, case)
        def run():
            b.bench_json_dumps([(obj, range(n))])
    else:
        def run():
            for _ in range(n):
                if case == 'custom':
                    json.dumps(b.SIMPLE_DATA, sort_keys=True)
                else:
                    json.dumps([object()], default=lambda _: 1)
    calls = []
    for mode in ('direct','reuse'):
        reuse.select(mode)
        before = count.value
        run()
        calls.append(count.value - before)
    print(case, n, *calls, sep=',')
    assert calls == [n, 0 if case in b.CASES else n]
