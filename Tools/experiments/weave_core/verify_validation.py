"""Audit the producer itself, independently from arithmetic simplification."""
import json
import sys
from unittest import TestCase
import _unified
import weave
from fixtures import documents, render
from field_demand import CHECK_ONLY, KEEP_TEXT, READ_VALUE
from prover import CHECK
from unified import LOAD, SUM

raises = TestCase().assertRaises
audit = getattr(_unified, 'validation_counts', None)
lo, hi = -2**63, 2**63-1
rows = [dict(quantity=x, price=y) for x in [lo, hi, -1, 0, 2**62, 9, -2**32, 1]
        for y in [lo, hi, 0, 10**12]] * 32
cancel = weave.compile('quantity*price-price*quantity')
partial = weave.compile('quantity+(price-price)')
control = weave.compile('quantity*price')
assert cancel.proof.demands == (CHECK_ONLY, CHECK_ONLY)
assert partial.proof.demands == (READ_VALUE,CHECK_ONLY)
docs = documents(rows)
for core, expected, checks in [
    (cancel, [0]*len(rows), 2),
    (partial, [r['quantity'] for r in rows], 1),
    (control, [r['quantity']*r['price'] for r in rows], 0),
]:
    for dst in weave.DESTINATIONS:
        for src, doc in docs.items():
            b = core.bind(src, dst)
            if audit:
                before = audit()
            value = b.native(doc)
            assert value == render(dst,expected), (src,dst,checks)
            if audit:
                counts = tuple(y-x for x,y in zip(before,audit()))
                assert counts == (checks*1024,(2-checks)*1024), (src,dst,counts)

# A redundant CHECK must never hide a LOAD.
p = _unified.compile(((0,'price',0),),bytes([CHECK,0,LOAD,0,SUM,0]),-1,True,b'\1',b'')
assert _unified.records(p,[dict(price=9)],None) == (9,)
for x in [hi+1,lo-1,2**64,-2**64,10**70]:
    for src,data in documents([dict(quantity=1,price=x)]).items():
        b = partial.bind(src,'sum')
        assert b.native(data) is NotImplemented, (src,x)
        assert b(data)==1
for src in weave.SOURCES:
    b = partial.bind(src,'sum')
    for bad in ['-', '+', '1e2', 'bad', '1__2', '']:
        data = documents([dict(quantity=3,price=bad)])[src]
        assert b.native(data) is NotImplemented
        with raises(ValueError):
            b(data)
    for good in ['1_000', ' 22 ', '١٢']:
        assert b(documents([dict(quantity=3,price=good)])[src]) == 3
j = partial.bind('json','sum')
assert j.native('[{"quantity":4,"price":null,"price":1,"extra":"雪"}]') == 4
assert j.native('[{"quantity":4,"price":9223372036854775808,"price":1}]') == 4
assert j.native('[{"quantity":4,"price":1,"price":9223372036854775808}]') is NotImplemented
assert j.native('[{"quantity":4,"price":1,"price":false}]') is NotImplemented
for spelling in ['00','+1','1e','1.']:
    with raises(json.JSONDecodeError):
        j('[{"quantity":4,"price":'+spelling+'}]')
# Exercise direct, whitespace, UCS-2 and UCS-4 scanner paths. A retained
# field and a validation-only field must agree on both signed endpoints.
for note in ('a', '£', '雪', '🕯'):
    for space in ('', ' '):
        for x in [lo-1, lo, -1, 0, 1, hi, hi+1, 10**20]:
            doc = ('[{"note":"'+note+'","quantity":'+str(x)+space+
                   ',"price":'+str(x)+space+'}]')
            assert j.native(doc) == (x if lo <= x <= hi else NotImplemented)
            assert j(doc) == x
        for number in ['-0.9','-1e2','2.0','1e8','-Infinity','NaN']:
            doc = '[{"quantity":3,"price":'+number+space+',"note":"'+note+'"}]'
            assert j.native(doc) is NotImplemented
xml = partial.bind('xml','sum')
for n in [lo,hi,lo-1,hi+1]:
    s = str(n)
    for i in range(1,len(s)):
        doc = '<r><row><quantity>4</quantity><price>'+s[:i]+'<!-- split -->'+s[i:]+'</price></row></r>'
        assert xml.native(doc) == (4 if lo<=n<=hi else NotImplemented)
assert xml.native('<r><row><price>9</price><price>bad</price><quantity>3</quantity></row></r>')==3
c = partial.bind('csv','sum')
assert c.native('quantity,price,price\n3,bad,+0000000000000000009\n')==3
assert c.native('quantity,price,price\n3,1,bad\n') is NotImplemented
old = sys.get_int_max_str_digits()
try:
    sys.set_int_max_str_digits(640)
    huge = '9'*641
    for src,data in documents([dict(quantity=3,price=huge)]).items():
        with raises(ValueError):
            partial.bind(src,'sum')(data)
    with raises(ValueError):
        j('[{"quantity":3,"price":'+huge+'}]')
finally:
    sys.set_int_max_str_digits(old)
for dst in ('str','csv','json'):
    keep = weave.compile_numeric('float(x)',policy='preserve',destination=dst)
    assert keep.demand == KEEP_TEXT
    assert 'VALIDATE|SPELLING' in weave.explain(keep)
    assert '1.2300' in keep(dict(x='1.2300'))
    with raises(ValueError):
        keep(dict(x='3e+'))
assert weave.compile_numeric('float(x)+float(y)',policy='preserve').demand == READ_VALUE
print('48 native batches, range, grammar, replay and spelling passed. Audit:',bool(audit))

# Compare token acceptance and errors against the unprojected decoder.
import random
rng = random.Random(512)
def outcome(fn, doc):
    try:
        return ('ok', fn(doc))
    except (ValueError, KeyError, TypeError, OverflowError) as exc:
        return (type(exc), getattr(exc,'pos',None))

def reference(doc):
    result = 0
    for record in json.loads(doc):
        quantity = int(record['quantity'])
        price = int(record['price'])
        result += quantity+(price-price)
    return result

for i in range(3000):
    number = ''.join(rng.choices('0123456789+-eE. \t',k=rng.randrange(26)))
    other = str(rng.randrange(-2**65,2**65))
    a,b = (number,other) if i%2 else (other,number)
    doc = '[{"quantity":'+a+',"price":'+b+'}]'
    assert outcome(j,doc)==outcome(reference,doc), doc
print('3000 JSON token checks passed')
