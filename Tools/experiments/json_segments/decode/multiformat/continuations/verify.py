import json
from pathlib import Path
import sys
from unittest.mock import patch

from pipeline import compile_source
from unified import compile_plan

source = Path('project.py').read_text()
f = compile_source(source)
plain = f.__wrapped__


def outcome(fn, doc):
    try:
        return ['ok', fn(doc)]
    except Exception as e:
        return [type(e).__name__, str(e)]


count = hits = 0
for line in sys.stdin:
    doc, expected = json.loads(line)
    count += 1
    got = outcome(f, doc)
    assert got == expected == outcome(plain, doc), (doc, expected, got)
    hits += f.native(doc) is not NotImplemented
assert count == 3000 and hits > 1200
print(count, 'independent comparisons,', hits, 'native')

for text in ['a', '\x7f', 'é', '\ud800', '𐀀', '\\', '\n', '"']:
    for n in (0, 12, 8192):
        rows = [dict(active=True, name=text*n, price=p, qty=2)
                for p in (4, -2**62, 0)]
        for ascii_only in (True, False):
            doc = json.dumps(rows, ensure_ascii=ascii_only)
            assert f.native(doc) == plain(doc)

doc = r'[{"name":"x","active":false,"price":8,"qty":3,"active":true,"na\u006de":"a\/b"}]'
assert f.native(doc) == plain(doc)
with patch.object(json, 'dumps', return_value='patched'):
    assert f(doc) == 'patched'
for bad in ['[', '[1]', '{}', 'null', doc+'x', doc[:-1], b'[]', '\ufeff[]',
            '[{"active":false,"ignore":"\\q"}]', '[{"active":false,"x":'+'9'*5000+'}]',
            '[{"active":true,"name":[],"price":1,"qty":2}]',
            '[{"active":true,"name":"a","qty":1,"price":2,"qty":null}]']:
    assert outcome(f, bad) == outcome(plain, bad), bad

other = compile_source("""def run(s):
    return json.dumps([{'é': x['label'], 'net': (x['a']-x['b'])*x['a']}
                       for x in json.loads(s) if x['ok'] and not x['cancel']])""")
doc = '[{"ok":false},{"a":7,"b":3,"ok":true,"cancel":0,"label":"abc"}]'
assert other.native(doc) == other.__wrapped__(doc)
for change in [source.replace('row[\'qty\']', 'abs(row["qty"])'),
               source.replace('json.loads(doc)', 'json.loads(doc, strict=False)'),
               source.replace("'total'", "'name'")]:
    assert not hasattr(compile_source(change), 'native')

p = compile_plan({k:(k,) for k in 'abc'}, 'a*b*c', 'a+b', 'a*c-b*c').json()
doc = '[{"a":1000000000000,"b":1000000000000,"c":0}]'
assert p.native(doc) == (0, 2000000000000, 0)
assert p.native(doc.replace('"c":0', '"c":1')) is NotImplemented
assert p.native('[{"a":0,"c":0}]') is NotImplemented
assert p.native('[{"a":0,"b":"bad","c":0}]') is NotImplemented
assert p.native('[{"a":0,"b":2,"c":3}]') == (0, 2, -6)
print('projection, fallback and zero proofs passed')

# Exercise both transfer rules independently of hand-selected identities.
import itertools
import random
rng = random.Random(517)


def expression(depth):
    if not depth or rng.randrange(4) == 0:
        return rng.choice('abc')
    op = rng.choice('+-*')
    return '(' + expression(depth-1) + op + expression(depth-1) + ')'


for _ in range(100):
    expr = expression(4)
    reference = compile('lambda a,b,c: '+expr, '<generated>', 'eval')
    calculate = eval(reference, {'__builtins__': {}})
    read = compile_plan({k:(k,) for k in 'abc'}, expr).json()
    for values in itertools.product((-2, 0, 3), repeat=3):
        doc = json.dumps([dict(zip('abc', values))])
        assert read.native(doc) == (calculate(*values),), (expr, values)
print('2700 generated arithmetic comparisons passed')
