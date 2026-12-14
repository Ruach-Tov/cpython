"""Run only with DEMAND_COUNTS extensions. No counters in timed binaries."""
import csv
import sys
from bench_filter import cases, fields, formula, reference
from unified import compile_plan

out = csv.writer(sys.stdout, lineterminator='\n').writerow
out('kind position pct stored deferred resumed rejected reduced'.split())
p = compile_plan(fields, formula, where='active')
for kind, pos, pct, doc in cases():
    result, *counts = getattr(p, kind)().native(doc)
    assert result == reference(kind, doc)
    assert counts[-2:] == [500-5*pct, 5*pct]
    out([kind, pos, pct, *counts])
j = p.json()
doc = '[{"active":false,"a":1,"b":2,"c":3,"d":4,"e":5,"f":6,"g":7,"h":8,"active":true}]'
result, *counts = j.native(doc)
assert result == (100,) and counts == [8,8,8,0,1]
out(['json','reversal',100,*counts])
