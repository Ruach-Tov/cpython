"""Compare with the ordinary function and print a stock-comparable digest."""
import _json, hashlib, json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from cases import SOURCE, workload
from projection import compile_source

native = getattr(_json, '_weave_project', None)
rng = random.Random(341)
digest = hashlib.sha256()
count = 0

def observe(fn, rows):
    try:
        return fn(rows)
    except (ValueError, KeyError, TypeError, OverflowError) as e:
        return (type(e).__name__, str(e))

def check(pair, rows, eligible=None):
    global count
    fn, reference, plan = pair
    expected = observe(reference, rows)
    result = observe(fn, rows)
    assert result == expected, (result, expected)
    if native and eligible is not None:
        direct = native(rows, *plan)
        assert (direct is not None) == eligible
        if eligible:
            assert direct == expected
    digest.update(ascii(result).encode() + b'\n')
    count += 1

base = compile_source(SOURCE)
if native:
    assert base[2][-1] == bytes([1,0,1,1,4,0,5,0])
for name in Path(__file__).with_name('split.txt').read_text().split()[1:]:
    source, rows, owners = workload(name)
    check(compile_source(source), rows, None if name == 'custom' else name != 'overflow')
texts = ['', '📦', 'Zürich', '\u007f', '\x00', '"\\', '\udfff', '漢字',
         'a'*513+'\n', 'x\t'*2048, True, False, None, -(2**64-1), 2**64-1]
inputs = [0, 1, -1, 2**63-1, -2**63, 2**63, -2**63-1, 2**100, 10**5000]
for x in inputs:
    for y in inputs:
        check(base, [dict(sku=77, qty=x, price=y)])
for op in ['+', '-', '*']:
    source = SOURCE.replace(' * ', ' '+op+' ').replace('"total"',repr('名"\n'))
    pair = compile_source(source)
    for _ in range(1200):
        rows = []
        for i in range(rng.randrange(1, 12)):
            data = [('sku',rng.choice(texts)),('qty',rng.randint(-10**6,10**6)),
                    ('price',rng.randint(-10**6,10**6)), ('ignored',object())]
            rng.shuffle(data)
            row = {k.encode().decode():v for k,v in data}
            del row['ignored']
            rows.append(row)
        check(pair, tuple(rows) if i%2 else rows, True)
for k in ('sku','qty','price'):
    row = dict(sku='abc',qty=2,price=3)
    del row[k]
    check(base, [row], False)
for x in [None,True,1.5,'a',2**90]:
    check(base, [dict(sku=1,qty=x,price=2)], False)
for expr in ('r["qty"] / r["price"]', 'r["price"] ** 2', 'r["qty"] + 1'):
    pair = compile_source(SOURCE.replace('r["qty"] * r["price"]',expr))
    assert pair[2] is None
    check(pair,[dict(sku=1,qty=2,price=3)])
class Row:
    pass
a, b = Row(), Row()
a.sku, a.price, a.qty = 'x', 1, 2
b.sku, b.qty = 'y', 3
check(base, [vars(a),vars(b)], False)
b.price = 4
check(base, [vars(a),vars(b)], True)
# No observable work before unsupported operations and lookups replay.
events = []
class D(dict):
    def __getitem__(self, key):
        events.append(key)
        return super().__getitem__(key)
class I(int):
    def __mul__(self, other):
        events.append('mul')
        rows[-1]['qty'] = 9
        return 5
rows = [dict(sku='a',qty=i,price=2) for i in range(16)]
rows.extend([D(sku='b',qty=I(4),price=2), dict(sku='c',qty=1,price=3)])
assert json.loads(base[0](rows))[-1]['total'] == 27
assert events == ['sku','qty','price','mul']
events.clear()
class K(str):
    __hash__ = str.__hash__
    def __eq__(self, key):
        events.append(key)
        return super().__eq__(key)
row = {K('sku'): 1, 'qty':2, 'price':3}
assert json.loads(base[0]([row]))[0]['total'] == 6
assert events == ['sku']
old = json.dumps
try:
    json.dumps = lambda arg: 'replaced'
    assert base[0]([]) == 'replaced'
finally:
    json.dumps = old
if native:
    for code in (b'', b'\xff', b'\x03\x00', bytes(66), b'\x01\x00\x05\x00'):
        try:
            native([], *base[2][:-1], code)
        except ValueError:
            pass
        else:
            raise AssertionError(code)
print(count, digest.hexdigest())
