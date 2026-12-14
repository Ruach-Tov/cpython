from pathlib import Path
import csv
import gc
import io
import json
import random
import sys
from xml.etree import ElementTree as ET

import _json
import _unified
import example
import lower
import unified

for mod in (_json, _unified):
    assert Path(mod.__file__).resolve().parent == Path(sys.argv[1]).resolve()
rng = random.Random(282)
checks = 0


def outcome(fn, doc):
    try:
        return repr(fn(doc))
    except (TypeError, ValueError, KeyError, IndexError, ET.ParseError, csv.Error, OverflowError) as e:
        return type(e), str(e), getattr(e, 'position', None)


def check(binding, doc, fast=False):
    global checks
    got = outcome(binding, doc)
    want = outcome(binding.reference, doc)
    assert got == want, (doc[:200], got, want)
    if fast:
        assert binding.native(doc) is not NotImplemented
    checks += 1


p = example.plan
for f, doc in example.examples:
    assert f.plan.program is p.program
    assert f.native(doc) == (23, 49, 1)

j = p.json()
c = p.csv({('order', 'price'): 'p', ('order', 'qty'): 'q'})
x = p.xml(attributes=[('order', 'qty'), ('tax',)])
for _ in range(500):
    rows = [tuple(rng.randrange(-1000, 1000) for _ in range(3)) for _ in range(rng.randrange(8))]
    stream = io.StringIO(newline='')
    w = csv.writer(stream)
    w.writerow(['q', 'p', 'notes', 'tax', 'p'])
    js = []
    nodes = []
    for a, b, t in rows:
        w.writerow([b, 'bad', 'x"y\r\n猫', t, a])
        items = [('order', dict(qty=b, price=a, tax=-3)), ('tax', t),
                 ('other', [{'price': None, 'order': {'qty': 'foo'}}]), ('price', 999)]
        rng.shuffle(items)
        js.append(dict(items))
        nodes.append(f'<row tax="{t}"><other><order qty="7"/></other>'
                     f'<order qty="{b}"><price>{a}</price><price>99</price></order></row>')
    expected = (sum(a*b+t for a,b,t in rows), sum(a*a for a,b,t in rows),
                sum(b-t for a,b,t in rows))
    for binding, doc in [(j, json.dumps(js)), (c, stream.getvalue()), (x, '<r>'+''.join(nodes)+'</r>')]:
        assert binding.native(doc) == expected
        check(binding, doc, True)

for tail in ['{"price":5,"qty":3}', '{"price":9}', '{}', 'null', '[]', '3', '[{"price":3}]',
             '{"price":1.2,"qty":3}', '{"price":true,"qty":7}', '{"price":99999999999999999999,"qty":2}']:
    doc = '[{"order":{"price":3,"qty":2},"tax":5,"ord\\u0065r":'+tail+'}]'
    check(j, doc)
    check(j, doc[:-1]+',{"bad":[1,]}]')
for doc in ['[]', '{}', '[null]', '[[]]', '[3]', '[{"order":[]}]', '[] garbage', '\ufeff[]',
            '[{"other":1e, "order": {}}]', '[{"order":{"price":1,"qty":2},"tax":0,"tax":1}]',
            '[{"order":{"price":1,"qty":2},"tax":0,"ignore":"\\uZZZZ"}]']:
    check(j, doc)

for doc in ['p,q,tax\n1,2', '', 'p,q,tax\n1,2,3,4', 'p,p,tax,q\n9,,3,4', 'p,q,tax\n"3",4,+5',
            'p,q,tax\n1,2,3\n\n1,"3""",5', 'p,q,tax\n１２,2,3', 'p,q,tax\n1,2,3\ud800',
            'p,q,tax\n1,2,3\n"1', 'p,q,tax\n'+'8'*99+',3,1']:
    check(c, doc)
limit = csv.field_size_limit(4)
try:
    check(c, 'p,q,tax,z\n1,2,3,abcdef')
finally:
    csv.field_size_limit(limit)

for doc in ['<r><row tax="3"><order qty="2"><price>4<x/>2</price></order></row></r>',
            '<r><row tax="2"><order qty="3"><price>2</price></order></row><z></r>',
            '<r><row tax="1"><order qty="4"><price>8</price></order></row></r>']:
    check(x, doc)
q = unified.compile_plan({'a':('同',), 'b':('同','同')}, 'a*b')
check(q.json(), '[{"同":{"同":4}}]')
q = unified.compile_plan({'a':('同',), 'b':('nested','同')}, 'a*b')
check(q.json(), '[{"同":4,"nested":{"同":2}},{"nested":{"同":12},"同":3}]', True)
check(q.xml(attributes=[('同',)]), '<r><row 同="2"><nested><同>4</同></nested></row></r>', True)

wide = {f'x{i}':(f'k{i}',) for i in range(32)}
p32 = unified.compile_plan(wide, '+'.join(wide))
check(p32.json(), json.dumps([{f'k{i}':i for i in range(32)}]*3), True)
check(p32.csv(), ','.join(f'k{i}' for i in range(32))+'\n'+','.join(map(str, range(32))), True)
check(p32.xml(attributes=p32.paths), '<r><row '+ ' '.join(f'k{i}="{i}"' for i in range(32))+'/></r>', True)
deep = unified.compile_plan(dict(x=('a',)*254, y=('y',)), 'x*y').json()
check(deep, '['+','.join(['{"y":7,"a":'+'{"a":'*253+'2'+'}'*254]*3)+']', True)

for fn in [lambda: _unified.compile(((1,'x',0),), b''),
           lambda: _unified.compile(((0,'x',32),), b'\1\0\5\0'),
           lambda: _unified.compile(((0,'x',0),), b'\1\1\5\0'),
           lambda: _unified.compile(((0,'x',0),(0,'x',1)), b'\1\0\5\0'),
           lambda: p.xml(attributes=[('order',)]),
           lambda: p.csv({('order','price'):'tax'})]:
    try:
        fn()
    except ValueError:
        checks += 1
    else:
        raise AssertionError(fn)

ns, bindings = lower.load(Path('../examples.py').read_text())
assert len(bindings) == 4 and len({id(b.plan.program) for b in bindings.values()}) == 1
for name, doc in [('csv_total','price,quantity\n7,3'), ('json_total','[{"price":7,"quantity":3}]'),
                  ('attribute_total','<r><row price="7" quantity="3"/></r>'),
                  ('child_total','<r><row><price>7</price><quantity>3</quantity></row></r>')]:
    assert ns[name](doc) == 21 and bindings[name].native(doc) == (21,)
ns['sum'] = lambda a: 99
assert ns['json_total']('[]') == 99
native = unified.compile_plan({'a':('a',)}, 'a*a').json().native
gc.collect()
assert native('[{"a":3}]') == (9,)
print(checks, 'comparisons and rejection checks passed, plus identity and frontend assertions')

# Reordered dense headers, sparse aliases and error precedence.
for names in [('p','q','tax'), ('tax','q','p'), ('q','p','tax')]:
    doc = ','.join(names)+'\n7,3,2\n2,7,5'
    check(c, doc, True)
check(j, '[{"order":{"price":1,"qty":2},"tax":3,"other":'+'8'*5000+'}]')
check(j, '[{"order":{"price":3,"qty":4},"tax":5,"order":{"qty":2}}]')
check(j, '[{"order":{"price":3,"qty":4},"tax":5,"order":{"qty":2,"price":1}}]', True)
check(j, '[{"order":{"price":3,"qty":4},"tax":5,"tax":{"n":7}}]')
print(checks, 'total counted checks')
