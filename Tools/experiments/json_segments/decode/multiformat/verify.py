"""Differential checks against independent library readers and Python arithmetic."""
import csv
from io import StringIO
import json
from pathlib import Path
import random
import sys
from xml.etree import ElementTree as ET

import _weave_formats as native
import weave

assert Path(native.__file__).resolve() == Path(sys.argv[1]).resolve()/'_weave_formats.so'
rng = random.Random(865)
count = 0
program = weave.compile_sum()


def result(fn, text):
    try:
        x = fn(text)
        return type(x), repr(x)
    except (ValueError, TypeError, KeyError, csv.Error, ET.ParseError, OverflowError) as e:
        return type(e), str(e), getattr(e, 'position', None)


def check(source, text, a='a', b='b', code=program, op=lambda x,y: x*y, record='row'):
    global count
    def reference(t):
        if source == 'csv':
            rows = csv.DictReader(StringIO(t, newline=''), dialect=csv.excel)
            return sum(op(int(r[a]), int(r[b])) for r in rows)
        if source == 'json':
            return sum(op(r[a], r[b]) for r in json.loads(t))
        rows = [r for r in ET.fromstring(t) if r.tag == record]
        if source == 'xml_attributes':
            return sum(op(int(r.attrib[a]), int(r.attrib[b])) for r in rows)
        return sum(op(int(r.findtext(a)), int(r.findtext(b))) for r in rows)
    actual = result(weave.bind(code, source, a, b, record=record), text)
    expected = result(reference, text)
    assert actual == expected, (source, text[:300], actual, expected)
    count += 1


for bad in [b'', b'x', b'\x01\x00', b'\x03\x00'+program, program*2,
            program[:-1]+b'\x01', b'\x01\x02'+program, program[:-2]*8+program]:
    try:
        native.validate(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(bad)
for expr in ['a', 'a // b', 'a / b', 'abs(a) + b', 'a ** b', 'a + c', 'a + b'*40]:
    try:
        weave.compile_sum(expr)
    except (ValueError, SyntaxError):
        pass
    else:
        raise AssertionError(expr)

for expr, op in [('a*b', lambda x,y:x*y), ('a+b', lambda x,y:x+y),
                 ('a-b', lambda x,y:x-y), ('a*(b-a)', lambda x,y:x*(y-x)),
                 ('(a+b)*(b-a)', lambda x,y:(x+y)*(y-x))]:
    code = weave.compile_sum(expr)
    for i in range(150):
        rows = [(rng.randint(-100000,100000), rng.randint(-50,50)) for _ in range(i%13)]
        if i % 7 == 0:
            rows.append((2**62, 1234))
        check('json', json.dumps([dict(a=x,b=y) for x,y in rows]), code=code, op=op)
        check('csv', 'b,a\n'+''.join(f'{y},{x}\n' for x,y in rows), code=code, op=op)
        check('xml_attributes','<r>'+''.join(f'<row a="{x}" b="{y}"/>' for x,y in rows)+'</r>',
              code=code, op=op)
        check('xml_children','<r>'+''.join(f'<row><b>{y}</b><a>{x}</a></row>' for x,y in rows)+'</r>',
              code=code, op=op)

for s in ['', '\n', 'a,b\r\n1,2\r3,4', 'a,b,a\n1,2,3', 'a,b,a\n1,2',
          'a,b\n+123,-2', 'a,b\n１,２', 'a,b\n 3 ,1_0', 'a,b\n1,2\n\n',
          'a,b\n3,', 'a,b\n3', 'a,b\n"2","4"', 'a,b\n"2"0,3', 'a,b\n1,"4',
          'a,b,c\n2,3,\ud800', 'a,b\n'+'8'*5000+',1', 'a,b\n4,5,6,7']:
    check('csv', s)
check('csv', '猫,€\n7,8', '猫','€')
check('csv', 'a,b\n2,5', 'b','b')
check('csv', '"a,b",x\n3,4', 'a,b','x')
old = csv.field_size_limit()
try:
    for limit in [0, 1, 2, 5, 30]:
        csv.field_size_limit(limit)
        check('csv', 'a,b,c\n1,2,"x""y"')
        check('csv', 'a,b,c\n1,2,猫')
finally:
    csv.field_size_limit(old)
for i in range(4000):
    payload = ''.join(rng.choices('a1,\n\r"猫\0 9', k=rng.randrange(40)))
    check('csv', 'a,x,b\r\n2,'+payload+',4\n1,ignored,3')
for body in ['<row a="1" b="2"/>', '<row a="1" b="2">', '<row/>', '<row a="2" a="3"/>',
             '<row><a>1</a><a>2</a><b>7</b></row>', '<row><a>2<!--x-->3</a><b>4</b></row>',
             '<row><a>2<z/>3</a><b>4</b></row>', '<row><a>&#49;2</a><b><![CDATA[4]]></b></row>',
             '<skip><row a="8" b="5"/></skip>', '<row a="hi" b="2"/><x>', '<row><a>&bad;</a></row>']:
    for mode in ('xml_children','xml_attributes'):
        check(mode, '<r>'+body+'</r>')
check('xml_children', '<r xmlns="u"><row><a>1</a><b>3</b></row></r>', '{u}a','{u}b',record='{u}row')
check('xml_attributes', '<r><row a="3"/></r>', 'a','a')
check('json','[{"a":7,"b":4,"a":3}]')
check('json','[{"a":3.5,"b":5}]')
print(count, 'matched')

# The compiler should derive identical bytes from distinct source expressions.
import frontend
from types import SimpleNamespace

data = Path('examples.py').read_text()
_, plans = frontend.compile_module(data, 'examples.py')
assert len(plans) == 4 and {p[0] for p in plans.values()} == {program}
ns = frontend.load(data, 'examples.py')
assert ns['csv_total']('price,quantity\n4,5') == 20
assert ns['json_total']('[{"price":4,"quantity":5}]') == 20
assert ns['attribute_total']('<r><row price="4" quantity="5"/></r>') == 20
assert ns['child_total']('<r><row><price>4</price><quantity>5</quantity></row></r>') == 20
ns['csv'] = SimpleNamespace(DictReader=lambda stream: [{'price':'6', 'quantity':'7'}])
assert ns['csv_total']('price,quantity\n4,5') == 42
ns['sum'] = lambda values: 'fallback'
assert ns['attribute_total']('<r/>') == 'fallback'
ns = frontend.load(data.replace('*', '-'), 'examples.py')
assert ns['csv_total']('quantity,price\n7,3') == -4
for expr in ['r[key]', 'r["a"] / r["b"]', 'r["a"] * h(r["b"])',
             'r["a"] + r["b"] + r["c"]', 'r["a"] * r["b"] if r else 0']:
    src = f'def f(s):\n return sum({expr} for r in json.loads(s))'
    assert not frontend.compile_module(src, 'decline.py')[1]
print('unmodified application frontend passed')
