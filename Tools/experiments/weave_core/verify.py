import csv
import gc
import json
import random
from xml.etree import ElementTree as ET
from unittest import TestCase
import _unified
import weave
from fixtures import documents, fixture, ordinary, render

raises = TestCase().assertRaises
p = weave.compile('quantity * price')
assert p.projection.plan.code == bytes.fromhex('01 00 01 01 04 00 05 00')
def matrix(plan):
    arms = [plan.bind(s,d) for s in weave.SOURCES for d in weave.DESTINATIONS]
    assert len(arms) == 16 and all(b.program is plan.program for b in arms)
    return arms

arms = matrix(p)
q = weave.compile('(price-quantity)*quantity+price', label='net,"£"')
other = matrix(q)
rng = random.Random(420)
tested = 0
for n in [0,1,32,1024] + [rng.randrange(1,35) for _ in range(100)]:
    rows = []
    for _ in range(n):
        row = dict(quantity=rng.randint(-999,999),price=rng.randint(-999,999),
                   note='skip, "unused"')
        rows.append(dict(reversed(row.items())) if rng.randrange(2) else row)
    docs = documents(rows)
    for b in arms + other:
        src, dst = b.source, b.destination
        data = docs[src]
        expected = (ordinary(src,dst,data) if b.program is p.program else
                    render(dst, ((r['price']-r['quantity'])*r['quantity']+r['price']
                                 for r in rows), 'net,"£"'))
        got = b.native(data)
        assert got is not NotImplemented, (src,dst,n)
        assert got == expected, (src,dst,n,got,expected)
        if dst == 'array':
            assert got.format == 'd' and bytes(got) == bytes(expected)
        tested += 1
print(tested, 'native comparisons')
for b in arms:
    d = b.destination
    docs = documents([dict(quantity=1,price=3),dict(quantity=2**62,price=7)])
    data = docs[b.source]
    assert b.native(data) == ordinary(b.source,d,data)
    assert b(data) == ordinary(b.source,d,data)
    if b.source == 'json':
        assert b('[{"price":1,"quantity":4,"price":3}]') == render(d,[12])
        with raises(json.JSONDecodeError):
            b('[{"quantity":2,"price":3},]')
    if b.source == 'xml':
        for _ in range(20):
            with raises(ET.ParseError):
                b('<data><row><price>2</price><quantity>3</quantity></row><bad>')
        assert b('<r><row><price>3</price><quantity> 4 </quantity></row></r>') == render(d,[12])
    if b.source == 'csv':
        assert b('quantity,price,price\n4,1,3\n') == render(d,[12])
    if b.source == 'dict':
        class Instance:
            pass
        x = Instance()
        x.quantity, x.price = 3, 4
        assert b.native((vars(x),)) == render(d,[12])
        del x.price
        with raises(KeyError):
            b([vars(x)])
        calls = []
        class Hook(dict):
            def __getitem__(self, key):
                calls.append(key)
                return super().__getitem__(key)
        assert b([Hook(quantity=4,price=3)]) == render(d,[12])
        assert calls == ['quantity','price']
view = p.bind('dict','array')(fixture(4)['dict'])
gc.collect()
assert view.tolist() == [-250,-486,-708,-916]
with raises(ValueError):
    _unified.records(p.program, [], (('bad',), b'\x06\x00', 8, 0))
with raises(ValueError):
    weave.compile('price / quantity')
print('overflow, errors, ownership and guard checks passed')
