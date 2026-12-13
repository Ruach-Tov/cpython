"""Differential checks against the parent scanner, including error positions."""
import hashlib
import json
import random
from pathlib import Path
import sys
import _json

assert Path(_json.__file__).resolve() == Path(sys.argv[1]).resolve() / '_json.so'
assert type(json._default_decoder.scan_once) is _json.make_scanner
digest = hashlib.sha256()
count = 0


def check(text, **opts):
    global count
    try:
        result = json.loads(text, **opts)
    except json.JSONDecodeError as exc:
        result = exc.msg, exc.pos, exc.lineno, exc.colno
    digest.update((ascii(result) + '\n').encode())
    count += 1


rng = random.Random(15)
keys = ['', 'a', 'ab', 'abc', 'abcd', 'a"b', 'a\\b', '\0', '\x1f', 'é', '字', '🐈',
        '\udfff', 'k'*63, 'k'*64, 'k'*65, 'same', 'saMe']
for i in range(200):
    pool = keys + ['xx%05dyy' % j for j in range(i)]
    rows = [dict.fromkeys(rng.sample(pool, min(70, len(pool))), i) for _ in range(6)]
    text = json.dumps(rows, ensure_ascii=i % 2 == 0)
    check(text)
    check(text, object_pairs_hook=list)
    check(text[:rng.randrange(256, len(text))])
    check(text.replace('same', r'\u0073ame'))
    check(text.replace('same', r'\u00zzame'))

for key in keys:
    entry = '{' + json.dumps(key, ensure_ascii=False) + ':1}'
    prefix = '[' + (entry + ',') * 40
    for j in range(len(entry)+1):
        check(prefix + entry[:j])
        check(prefix + entry[:j] + '"]')
    for suffix in ['x', '"', '\\', '\0', '🐈']:
        check(prefix + '{"' + key + suffix + '":2}]')

for strict in [False, True]:
    check('[' + ','.join(['{"a\nb":2}']*64) + ']', strict=strict)

doc = '[' + ','.join([r'{"longname":1,"long\u006eame":2,"longname":3}']*32) + ']'
pairs = json.loads(doc, object_pairs_hook=list)
assert all(k is pairs[0][0][0] for row in pairs for k, _ in row)
assert all([v for k, v in row] == [1, 2, 3] for row in pairs)
assert json.loads(doc) == [{'longname': 3}]*32
busy = False


def hook(obj):
    global busy
    if not busy:
        busy = True
        assert decoder.decode(doc) == [{'longname': 3}]*32
        busy = False
        return obj.pop('longname')
    return obj


decoder = json.JSONDecoder(object_hook=hook)
assert decoder.decode(doc) == [3]*32
print(count, digest.hexdigest())
