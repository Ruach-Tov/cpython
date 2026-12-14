"""Filter before operand access. Compare native and replay paths with Python."""
import csv
import io
import json
from pathlib import Path
import random
import sys
from xml.etree import ElementTree as ET

import _json
import _unified
import lower
from unified import compile_plan

for mod in (_json, _unified):
    assert Path(mod.__file__).resolve().parent == Path(sys.argv[1]).resolve()
rng = random.Random(71)
checks = 0


def outcome(f, text):
    try:
        return repr(f(text))
    except (ArithmeticError, ValueError, KeyError, TypeError, IndexError, ET.ParseError, csv.Error) as exc:
        return type(exc), str(exc), getattr(exc, 'position', None)


def check(binding, doc, fast=False):
    global checks
    expected = outcome(binding.reference, doc)
    assert outcome(binding, doc) == expected, (doc[:300], expected, outcome(binding, doc))
    if fast:
        assert repr(binding.native(doc)) == expected, doc[:200]
    checks += 1


fields = dict(a=('a',), b=('b',), flag=('active',))
plan = compile_plan(fields, 'a*b', 'a-b', where='flag')
assert plan.code == compile_plan(fields,'a*b','a-b').code
j, c, x, attr = plan.json(), plan.csv(), plan.xml(), plan.xml(attributes=plan.paths)
for _ in range(350):
    # Invalid inactive operands must not affect later accepted rows.
    rows = []
    totals = [0, 0]
    for i in range(rng.randrange(1, 14)):
        active = rng.choice([0, 0, 0, 1, -1])
        a, b = rng.randrange(-1000, 1000), rng.randrange(-1000, 1000)
        if active:
            totals[0] += a*b
            totals[1] += a-b
        else:
            a, b = rng.choice([('bad', 'data'), (a, b), ('', ''), ('9'*40, '0')])
        items = [('a', a), ('b', b), ('active', active)]
        rng.shuffle(items)
        rows.append(dict(items))
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    children = ''.join('<row>'+''.join(f'<{k}>{v}</{k}>' for k,v in row.items())+'</row>' for row in rows)
    attrs = ''.join('<row '+' '.join(f'{k}="{v}"' for k,v in row.items())+'/>' for row in rows)
    for binding, doc in ((j, json.dumps(rows)), (c, buf.getvalue()),
                         (x, '<r>'+children+'</r>'), (attr, '<r>'+attrs+'</r>')):
        assert binding.native(doc) == tuple(totals), (doc, totals)
        check(binding, doc, True)

for i in range(600):
    values = [('active', False), ('a', -7), ('b', 5)]
    for k in range(rng.randrange(1,12)):
        key = rng.choice(['active','a','b','noise'])
        value = rng.choice([True,False,0,1,2,-31,None,{},[1],3.5,'bad',10**22])
        values.append((key, value))
    doc = '[{'+','.join(json.dumps(k)+':'+json.dumps(v) for k,v in values)+'}]'
    check(j, doc)

for doc in ['[{"active":false,"a":-7,"b":5,"active":true}]',
            '[{"active":false,"a":-999999999999999999,"b":1,"act\\u0069ve":true}]',
            '[{"active":false,"a":3,"a":9,"b":-1,"active":1,"a":4}]',
            '[{"active":true,"a":null,"active":false}]',
            '[{"active":false,"a":"not a number"}]', '[{"active":false}]',
            '[{"active":false,"a":1,"b":2,"active":true},{"active":false}]']:
    check(j, doc, True)
for doc in ['[{"active":false,"a":1e}]', '[{"active":false,"a":"\\uXXXX"}]',
            '[{"active":false,"a":'+('7'*4500)+'}]', '[{"active":false}] trailing',
            '[{"active":false,"a":1000000000000000000,"b":2,"active":true}]',
            '[{"active":false,"a":1.5,"b":2,"active":true}]',
            '[{"active":true,"a":3,"b":4,"active":{}}]', '[{}]']:
    check(j, doc)

nested = compile_plan(dict(a=('order','price'), b=('order','qty'), f=('flags','yes')),
                      'a*b', where='f')
for doc in ['[{"flags":{"yes":false},"order":{"price":-3,"qty":7},"flags":{"yes":true}}]',
            '[{"flags":{"yes":false},"order":{"price":3,"qty":7},"order":{"qty":9},"flags":{"yes":true}}]',
            '[{"flags":{"yes":false},"order":{"price":3,"qty":7},"flags":{}}]']:
    check(nested.json(), doc)
check(nested.xml(), '<r><row><flags><yes>0</yes></flags><order/></row></r>', True)
check(x, '<r><row><active>0</active><active>1</active></row></r>', True)
check(x, '<r><row><active>0</active><a></b></row></r>')
check(attr, '<r><row active="0" a="x" a="y"/></r>')
check(x, '<r><row><active>1</active><a>2<x/>3</a><b>4</b></row></r>')
check(x, '<r><row><active>bad</active><active>0</active></row></r>')
check(c, 'a,b,active\n'+'1,2,1\n'*30+'bad,,0\n1,2,1\n', True)
check(c, 'active,a,b,active\n1,x,x,0\n0,3,4,1\n', True)
check(c, 'a,b,active\n1,2\n')
check(c, 'active,a,b\n0,"a\nb",x\n1,4,7', True)
old = csv.field_size_limit(8)
try:
    check(c, 'active,a,b\n0,0123456789,7')
finally:
    csv.field_size_limit(old)

alias = compile_plan(dict(a=('a',), b=('b',)), 'a*b', where='a')
check(alias.json(), '[{"a":false},{"a":true,"b":3}]', True)
check(alias.csv(), 'a,b\n0,bad\n2,3', True)
for guard in (-2, 32, 5):
    try:
        _unified.compile(plan.edges, plan.code, guard, True)
    except ValueError:
        pass
    else:
        raise AssertionError(guard)

source = Path('examples.py').read_text()
ns, bindings = lower.load(source)
original = {}
exec(source, original)
assert len(bindings) == 4 and len({id(b.plan.program) for b in bindings.values()}) == 1
for name, doc in [('json_total','[{"active":false},{"active":true,"price":2,"qty":5}]'),
                  ('csv_total','active,price,qty\n0,ignored,x\n1,2,5'),
                  ('xml_total','<r><row><active>0</active></row><row><price>2</price><active>1</active><qty>5</qty></row></r>'),
                  ('attribute_total','<r><row active="0"/><row active="1" price="2" qty="5"/></r>')]:
    assert original[name](doc) == ns[name](doc) == 10
    assert bindings[name].native(doc) == (10,)
assert 'json_total' not in lower.load(source.replace("if r['active']", "if not r['active']"))[1]
ns['sum'] = lambda rows: 42
assert ns['json_total']('[]') == 42
print(checks, 'conditional comparisons passed plus frontend, slot and sharing assertions')
