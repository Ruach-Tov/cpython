from pathlib import Path
import gc
import random
import sys
from xml.etree import ElementTree as ET

import _demand
import demand
import example
import lower

assert Path(_demand.__file__).resolve().parent == Path(sys.argv[1]).resolve()
rng = random.Random(197)
checks = 0


def outcome(fn, *args):
    try:
        return fn(*args)
    except (TypeError, KeyError, ValueError, ET.ParseError) as e:
        return type(e), str(e), getattr(e, 'position', None), getattr(e, 'code', None)


def check(plan, doc, fast=False):
    global checks
    expected = outcome(plan.reference, doc)
    assert outcome(plan, doc) == expected, (plan.paths, doc, expected, outcome(plan, doc))
    if fast:
        assert ET.fromstring(doc, parser=plan.parser()) == expected
    checks += 1


plan = demand.compile_plan('row', dict(a=('o','p'), b=('o','@q'), c=('@t',),
                                      x=('o','p'), unused=('never',)), 'a*b+c', 'a*x', 'c-b')
assert len(plan.paths) == 3 and len(plan.edges) == 4
for i in range(1500):
    values = [str(rng.randrange(-1000, 1000)) for _ in range(4)]
    if i % 3 == 0:
        values[rng.randrange(3)] = rng.choice(['１２', ' +1 ', '1_000', 'x', '', '8'*72, '3&#52;'])
    a, b, c, d = values
    row = (f'<row t="{c}"><skip><o q="0"><p>8</p></o></skip><o/><o q="{b}">'
           f'<p>{a}</p><p>{d}</p></o><o q="9"><p>6</p></o></row>')
    check(plan, '<r><z>'+row+'</z>'+row*rng.randrange(1, 4)+'</r>', i%3 != 0)

for doc in ['<r/>', '<r><row/></r>', '<r><row t="x"><o q="8"><p>1</p></o></row><x></r>',
            '<r><row t="2"><o q="9"><p>2<x/>7</p></o></row></r>', '<r><x>&bad;</x></r>',
            '<r><row t="2"><o q="9"><p>999999999999999999</p></o></row></r>']:
    check(plan, doc)

nsplan = demand.compile_plan('{u}row', dict(x=('{u}v',), y=('{u}v','@{u}a')), 'x*y')
doc = '<r xmlns:a="u"><a:row><a:v a:a="3">-&#49;<![CDATA[2]]></a:v></a:row></r>'
check(nsplan, doc, True)
for encoding in ('utf-8', 'utf-16'):
    data = doc.encode(encoding)
    for i in range(len(data)+1):
        p = nsplan.parser()
        p.feed(data[:i])
        p.feed(data[i:])
        assert p.close() == (-36,)
        checks += 1
p = nsplan.parser()
del nsplan
gc.collect()
assert ET.fromstring(doc, parser=p) == (-36,)

fields = {f'x{i}': (f'v{i}',) for i in range(32)}
wide = demand.compile_plan('row', fields, '+'.join(fields))
check(wide, '<r><row>'+''.join(f'<v{i}>{i}</v{i}>' for i in range(32))+'</row></r>', True)
deep = demand.compile_plan('row', {'a': ('x',)*255}, 'a')
check(deep, '<r><row>'+'<x>'*255+'2'+'</x>'*255+'</row></r>', True)

good = ((0, 'x', 0, 0),)
wire = bytes([1, 0, 5, 0])
for edges, code in [(good, b''), (good, wire[:-1]), (good, bytes([1, 1, 5, 0])),
                    (good, bytes([4, 0, 5, 0])), (good, wire*17), (good, wire*140),
                    (good*2, wire), (((1,'x',0,0),), wire), (((0,'x',0,32),), wire),
                    (((0,'x',1,-1),(1,'y',0,0)), wire), (((0,'x',0,-1),), wire),
                    (((0,'x',2,0),), wire), (((0,'x',0,0),(0,'x',0,1)), wire)]:
    try:
        _demand.compile('row', edges, code)
    except ValueError:
        checks += 1
    else:
        raise AssertionError((edges, code))

source = Path('example.py').read_text()
ns, plans = lower.load(source)
assert len(plans['totals'].paths) == 3
for a in ['2', '', '2.1', ' 5', '8'*100, '1<b/>3']:
    for tax in ['', 'tax="3"', 'tax="invalid"']:
        for suffix in ['</r>', '<ignored></r>']:
            doc = f'<r><row {tax}><order><price>{a}</price><qty>4</qty></order></row>'+suffix
            assert outcome(ns['totals'], doc) == outcome(example.totals, doc)
            checks += 1
ns['int'] = lambda x: 5
assert ns['totals']('<r><row tax="3"/></r>') == (30, 25, 0)
assert not lower.load(source.replace('order/price', './/price'))[1]
assert not lower.load(source.replace('r.tag ==', 'r.tag !='))[1]
print(checks, 'demand checks passed')
