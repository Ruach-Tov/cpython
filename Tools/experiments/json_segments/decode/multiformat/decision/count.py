import csv
import sys
from bench_decision import compile_plan, fields, formulas, conditions, cases, reference

out = csv.writer(sys.stdout, lineterminator='\n').writerow
out('kind order pct mode stored deferred resumed rejected reduced'.split())
for early in (False, True):
    p = compile_plan(fields, *formulas, where=conditions, withdraw=early)
    for kind, order, pct, doc in cases():
        v, *counts = getattr(p, kind)().native(doc)
        assert v == reference(kind, doc)
        out([kind, order, pct, 'early' if early else 'eager', *counts])

p = compile_plan(dict(price=('price',), sold=('sold',), returned=('returned',)),
                 'price', 'price', where=('sold','returned'))
for text, result, counters in [
    ('{"sold":true,"price":9,"returned":true}', (9,9), [1,0,0]),
    ('{"sold":false,"price":9,"returned":true}', (0,9), [1,1,1]),
    ('{"sold":false,"price":9,"returned":false}', (0,0), [0,1,0]),
    ('{"sold":false,"returned":false,"price":9,"sold":true}', (9,0), [1,1,1]),
]:
    v, *counts = p.json().native('['+text+']')
    assert v == result and counts[:3] == counters, (v, counts)

# A later false proves rejection even before the left operand arrives.
p = compile_plan(dict(a=('a',), b=('b',), price=('price',)), 'price', where='a and b')
v, *counts = p.xml().native('<r><row><b>0</b><price>99</price><a>1</a></row></r>')
assert v == (0,) and not counts[0]
