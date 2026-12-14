"""Prove progress using native-only results, Python oracles and optional counters."""
import gc
import json
import random
import sys
from unittest import TestCase
import xml.etree.ElementTree as ET
import _unified
import weave
from fixtures import documents, render
from transduce import project

raises = TestCase().assertRaises
rng = random.Random(971)
lo, hi = -2**63, 2**63-1
count = 0
progress = getattr(_unified, 'progress', None)


def check(plan, pairs, answers, counters=None):
    global count
    docs = documents([dict(quantity=x, price=y) for x,y in pairs])
    for dst in weave.DESTINATIONS:
        expected = render(dst, answers)
        for src, doc in docs.items():
            binding = plan.bind(src, dst)
            if progress:
                before = progress()
            got = binding.native(doc)
            if progress and counters:
                delta = tuple(b-a for a,b in zip(before, progress()))
                assert delta == counters, (src,dst,delta,counters)
            assert got is not NotImplemented, (src,dst,pairs[:3])
            assert got == expected, (src,dst,got,expected)
            if dst == 'array':
                assert bytes(got) == bytes(expected)
            count += 1


prod = weave.compile('quantity*price')
for pos in (0,512,1023):
    pairs = [(2,7)]*1024
    pairs[pos] = (2**62, 7)
    check(prod, pairs, [x*y for x,y in pairs], (1024,1,0,1023))

# A live prefix survives overflow inside the right subtree. One addition
# and one subtraction complete before the multiply needs promotion.
expr = weave.compile('(quantity+price) - ((quantity-price)*price)')
pairs = [(8,3), (10**12, -10**12), (5,2)]
check(expr, pairs, [x+y-(x-y)*y for x,y in pairs], (3,1,0,10))

# Proven cancellation avoids even the first overflowing intermediate.
cancel = weave.compile('quantity*price - price*quantity')
check(cancel, [(hi,hi), (lo,lo), (hi,lo)], [0]*3, (3,0,0,0))
for xy in ([(hi,1),(1,1),(lo,1)], [(lo,1),(-1,1),(hi,1)],
           [(hi,1),(hi,1),(hi,hi),(lo,1),(lo,1),(lo,hi)]):
    check(prod, xy, [x*y for x,y in xy])
if progress:
    for src,doc in documents([dict(quantity=x,price=1) for x in (hi,1,lo)]).items():
        before = progress()
        assert prod.bind(src,'sum').native(doc) == 0
        assert tuple(b-a for a,b in zip(before,progress())) == (3,0,1,3)

pool = [lo,lo+1,-10**18,-3,-1,0,1,2,10**18,hi-1,hi]
for code, fn in [
    ('quantity+price', lambda x,y:x+y),
    ('quantity-price', lambda x,y:x-y),
    ('quantity*price', lambda x,y:x*y),
    ('(quantity-price)*(quantity+price)', lambda x,y:(x-y)*(x+y)),
    ('quantity+price*price-quantity', lambda x,y:x+y*y-x),
    ('quantity*(price+quantity*price)-price', lambda x,y:x*(y+x*y)-y),
]:
    plan = weave.compile(code)
    for _ in range(40):
        pairs = [(rng.choice(pool),rng.choice(pool)) for _ in range(15)]
        check(plan, pairs, [fn(x,y) for x,y in pairs])

# Writers free private carry objects on failures. Another run remains valid.
for d in weave.DESTINATIONS:
    j, x = prod.bind('json',d), prod.bind('xml',d)
    for _ in range(12):
        with raises(json.JSONDecodeError):
            j('[{"quantity":999999999999,"price":999999999999},')
        with raises(ET.ParseError):
            x('<r><row><price>999999999999</price><quantity>999999999999</quantity></row>')
    assert j.native('[]') == x.native('<r/>') == render(d,[])
    for src,doc in documents([dict(quantity=hi,price=hi),
                              dict(quantity=hi+1,price=2)]).items():
        binding = prod.bind(src,d)
        assert binding.native(doc) is NotImplemented
        assert binding(doc) == render(d, [hi*hi, (hi+1)*2])

# Multiple output slots retain independent totals.
p = project(('product','int','quantity*price'),('plus','int','quantity+price'))
for src,doc in documents([dict(quantity=hi,price=hi),dict(quantity=2,price=3)]).items():
    if src == 'dict':
        assert _unified.records(p.plan.program, doc, None) == (hi*hi+6,hi*2+5)
    else:
        assert getattr(p.plan,src)().native(doc) == (hi*hi+6,hi*2+5)

huge = weave.compile('*'.join(['quantity']*40))
row = [dict(quantity=hi)]
assert huge.bind('dict','sum').native(row) == hi**40
with raises(OverflowError):
    huge.bind('dict','array').native(row)
old = sys.get_int_max_str_digits()
try:
    sys.set_int_max_str_digits(640)
    for dst in ('json','csv'):
        with raises(ValueError):
            huge.bind('dict',dst).native(row)
finally:
    sys.set_int_max_str_digits(old)
gc.collect()
print(count, 'native continuation comparisons passed, audit enabled:', bool(progress))
