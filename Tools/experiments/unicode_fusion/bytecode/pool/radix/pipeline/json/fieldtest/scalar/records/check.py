"""Differential record tests. Compare exact output, exception details and calls."""
import hashlib, json, random
rng = random.Random(104)
digest = hashlib.sha256()
count = 0
events = []

class D(dict):
    def items(self):
        events.append('items')
        return list(super().items())[::-1]

class S(str):
    def __eq__(self, other):
        events.append('eq')
        return super().__eq__(other)
    __hash__ = str.__hash__

def check(x, **kw):
    global count
    events.clear()
    try:
        result = json.dumps(x, **kw)
    except (TypeError, ValueError, OverflowError) as e:
        result = type(e).__name__, str(e), getattr(e, '__notes__', None)
    digest.update(ascii((result, events)).encode() + b'\n')
    count += 1

values = [1, -2**63, 2**110, True, None, [], {}, '😀', 'ä', '\ud800', '\n"\\',
          0.5, -0., 1e-10, [1]*64, [0.5]*128, {'key': 'value'}]
for i in range(3000):
    keys = ['field%d' % j for j in range(rng.randint(2, 9))]
    if i%5 == 0:
        keys[0] = rng.choice(['\x7f', '"', '\n', 'ü', '🕯', S('sub'), 123, '', 'a'*512])
    rows = [{k: rng.choice(values) for k in keys} for _ in range(rng.randint(4, 18))]
    if i%3 == 0:
        row = rows[-1]
        rows[-1] = rng.choice([D(row), dict(reversed(row.items())), {}, None, rows[0]])
    if i%2:
        rows = tuple(rows)
    opts = dict(ensure_ascii=bool(i%2), separators=rng.choice([(',', ':'), (', ', ': '),
                ('', ''), ('|', '=>'), ('æ', '→'), ('x'*513, ':')]))
    check(rows, **opts)
    check({'first': rows, 'second': [rows, 1]}, **opts)
    check(rows, sort_keys=True)
    check(rows, indent=1)
for width, n in [(32,256), (32,257), (33,6), (2,4096), (2,4097)]:
    keys = list(map(str, range(width)))
    check([dict.fromkeys(keys, i) for i in range(n)])
rows = [dict(a=i, b='x') for i in range(8)]
for v in [rows, rows[-1], object(), float('nan'), 10**5000]:
    rows[-1]['b'] = v
    check(rows, allow_nan=False)
    check(rows, default=lambda _: events.append('default') or 'ok')
rows[-1]['b'] = 1
for _ in range(100):
    check(rows)
    rows = [rows]
print(count, digest.hexdigest())
