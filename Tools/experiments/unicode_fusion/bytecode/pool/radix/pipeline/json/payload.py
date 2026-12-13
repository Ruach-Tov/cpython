import os, sys, pathlib, json
from ensemble import development, holdouts
sys.path.insert(0, os.environ['B'] + '/pool/radix/inputs')
from workloads import schedule
from workloads import digest
from workloads import references
payload = {}
refs = references()
calls = 0

def watch(frame, event, arg):
    global calls
    if event == 'call' and frame.f_code is json.dumps.__code__:
        calls += 1

def capture(name, fn):
    global calls
    calls = 0
    sys.setprofile(watch)
    try:
        batch = fn()
    finally:
        sys.setprofile(None)
    if name in refs:
        assert digest(batch) == refs[name]
    print(name, len(batch), calls, flush=True)
    payload[name] = [b.decode() for b in batch]
for suite in (development, holdouts):
    for name, n, f in suite():
        if name.startswith('json_'):
            break
        capture(name, lambda: [f(i) for i in range(n)])
capture('schedule', lambda: [schedule()])
pathlib.Path(__file__).with_name('payload').write_text(json.dumps(payload))
