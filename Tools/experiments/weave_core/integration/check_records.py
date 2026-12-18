"""Compare main-script recognition with unmodified Python and require native hits."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parents[1] / 'json_segments/decode/infer/app.py'


class RecordTests(unittest.TestCase):
    def compare(self, source):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory, 'records.py')
            script.write_text(source, encoding='utf-8')
            for mode in ('off', 'on', 'explain'):
                command = [sys.executable, '-I', '-B', '-X', 'weave=' + mode, script]
                p = subprocess.run(command, capture_output=True, text=True, timeout=30)
                self.assertEqual(p.returncode, 0, p.stderr)
                if mode == 'off':
                    reference = p.stdout
                self.assertEqual(p.stdout, reference)
                if mode != 'explain':
                    self.assertEqual(p.stderr, '')
            return p.stderr

    def test_original_and_loops(self):
        log = self.compare(ORIGINAL.read_text() + '''
import sys
def subtotal(rows):
    n = 0
    for r in rows:
        n += r["quantity"] * r["price"]
    return n

def net(doc):
    rows = json.loads(doc)
    return sum(r['price'] - r['quantity'] for r in rows)

def distance(xs):
    return sum((x-y)**2 for x in xs for y in xs)

assert '_weave_core.weave' not in sys.modules
for rows in ([], [dict(price=7, quantity=3)] * 1024,
             [dict(price=2**62, quantity=11)]):
    doc = json.dumps(rows)
    print(total(doc), prices(doc), subtotal(tuple(rows)), net(doc))
    assert ('_weave_core.weave' in sys.modules) == (sys._xoptions['weave'] != 'off')
print(distance(list(range(256))))
print(total('[{"price":1,"price":9,"quantity":4}]'))
''')
        for fragment in ('json -> sum | inferred price*quantity',
                         'dict -> sum | inferred quantity*price',
                         'json -> sum | inferred price-quantity',
                         'json -> sum | inferred price\n', 'reduced |'):
            self.assertIn(fragment, log)

    def test_replay(self):
        log = self.compare(ORIGINAL.read_text() + '''
def amount(rows):
    return sum(r['price'] for r in rows)

class Row(dict):
    def __getitem__(self, key):
        print('read', key)
        return 8

for x in (2.5, True, "3", 2**100, None):
    rows = [dict(price=x, quantity=3)]
    for f, arg in ((amount, rows), (total, json.dumps(rows))):
        try:
            value = f(arg)
            print(type(value), value)
        except Exception as e:
            print(type(e), e.args)
for doc in ('[{}]', '[1]', '[{"price": 4},', 'null', '[] trailing'):
    try:
        print(total(doc))
    except Exception as e:
        print(type(e), e.args)
print(amount([Row(price=4)]), amount(iter([{'price': 2}])))
print(prices('[{"price":3}]'))
sum = lambda it: 79
print(prices('[{"price":3}]'))
del sum
json.loads = lambda s: [{'price': 17}]
print(prices('[{"price":3}]'))
''')
        for fragment in ('record guard', 'changed sum', 'decoder guard'):
            self.assertIn(fragment, log)

    def test_all_sources(self):
        # Test the public syntax in fresh command-line interpreters. Native
        # diagnostics are required independently of numerical agreement.
        sources = {
            'dict': ('data', "r['x']", "r['y']"),
            'json': ('json.loads(data)', "r['x']", "r['y']"),
            'csv': ("csv.DictReader(io.StringIO(data, newline=''))", "int(r['x'])", "int(r['y'])"),
            'xml': ("ET.fromstring(data).findall('row')", "int(r.findtext('x'))", "int(r.attrib['y'])"),
        }
        script = r'''
import io, csv, json
from xml.etree import ElementTree as ET
rows = [dict(x=x, y=y) for x, y in [(1, 0), (0, 10), (-1, 7), (2**62, 5)]]
docs = dict(dict=rows, json=json.dumps(rows),
            csv='x,y\r\n' + ''.join('{x},{y}\r\n'.format(**r) for r in rows),
            xml='<data>' + ''.join('<row y="{y}"><x>{x}</x></row>'.format(**r)
                                  for r in rows) + '</data>')
'''
        for kind, (source, x, y) in sources.items():
            script += f'''
def total_{kind}(data):
    rows = {source}
    result = 0
    for r in rows:
        if {x} >= 0 and {y}:
            result += {x} * {y}
    return result

def scalar_{kind}(data):
    return [{x} * {y} for r in {source} if {x} > -1 if {y}]

def pair_{kind}(data):
    return [({x}, {x} * {y}) for r in {source} if not {y} or {x} != 0]

for f in (total_{kind}, scalar_{kind}, pair_{kind}):
    print(f(docs['{kind}']))
'''
        log = self.compare(script)
        for source in sources:
            for dest in ('sum', 'list', 'tuple-list'):
                self.assertIn(f'Core {source} -> {dest} | inferred', log)

    def test_projection_and_predicate_edges(self):
        log = self.compare(ORIGINAL.read_text() + '''
def kept(doc):
    return [r['x'] for r in json.loads(doc) if r['x'] > 0]
def identity(rows):
    return [(r['x'], r['x']) for r in rows if r['ok']]
def selected(doc):
    return sum(r['x'] for r in json.loads(doc) if r['ok'] <= 2)
print(pairs('[{"price":3,"quantity":7}]'))
x = int('100000009')
a, b = identity([dict(x=x, ok=True)])[0]
print(a is x, b is x)
print(kept('[{"x":true},{"x":2}]'))
print(kept('[{"x":-1,"x":2},{"x":3,"x":-5}]'))
print(selected('[{"ok":9,"x":7,"ok":1},{"ok":1,"ok":10}]'))
for doc in ('[{"ok":5}]', '[{"ok":0}]', '[{"x":2}]', '[{"ok":1,"x":1.5}]'):
    try:
        print(selected(doc))
    except Exception as exc:
        print(type(exc), exc.args)
''')
        self.assertIn('inferred price, quantity', log)
        self.assertIn('inferred x, x', log)
        self.assertIn('x>0', log)
        self.assertIn('ok<=2', log)

    def test_text_guards(self):
        log = self.compare(r'''
import csv, io
import xml.etree.ElementTree as ET
def prices(text):
    return [int(r['price']) for r in csv.DictReader(io.StringIO(text))]
def amounts(text):
    return [int(r.find('x').text) * int(r.get('y')) for r in ET.fromstring(text).findall('row')]
print(amounts('<d><row y="5"><x>9</x></row></d>'))
def units(text):
    return sum(int(r.findtext('qty')) for r in ET.fromstring(text).findall('row'))
for fn, data in ((prices, ['price\n2\n', 'price\n 3\n', 'price\n1_2\n', 'price\nno\n',
                          'price,price\n1,3\n', 'price\r4\r', 'price\n١٢\n']),
                 (units, ['<d><row><qty>9</qty></row></d>', '<d><row/></d>',
                          '<d><row><qty>4</qty><qty>8</qty></row></d>', '<d>'])):
    for text in data:
        try:
            print(fn(text))
        except Exception as exc:
            print(type(exc), exc.args)
int = lambda x: 31
print(prices('price\n8\n'), units('<d><row><qty>3</qty></row></d>'))
del int
csv.DictReader = lambda f: [{'price':'13'}]
parse = ET.fromstring
ET.fromstring = lambda s: parse('<d><row><qty>14</qty></row></d>')
print(prices('price\n1\n'), units('<d/>'))
''')
        self.assertIn('amounts  Core xml -> list | inferred x*y', log)
        self.assertIn('changed int', log)
        self.assertIn('csv input or decoder guard', log)
        self.assertIn('xml input or decoder guard', log)

    def test_thresholds(self):
        import json
        import operator
        import random
        from _weave_core import weave

        rng = random.Random(471)
        for op, compare in enumerate((operator.lt, operator.le, operator.eq,
                                      operator.ne, operator.gt, operator.ge)):
            for kind in ('json', 'xml', 'csv', 'dict'):
                for dest in ('sum', 'list', 'tuple-list'):
                    expressions = ('x*y', 'x') if dest == 'tuple-list' else ('x*y',)
                    native = weave.inferred(kind, dest, expressions, 'x and y',
                                            {'x': (op, -1)}, set())
                    for _ in range(140):
                        rows = [dict(x=rng.choice([-2**63, 2**62, -1, 1, 0, -2, 5]),
                                     y=rng.choice([0, 1, 2, 7, 2**61, -5]))
                                for _ in range(rng.randrange(15))]
                        if kind == 'json':
                            data = json.dumps(rows)
                        elif kind == 'xml':
                            data = '<d>' + ''.join('<row><y>{y}</y><x>{x}</x></row>'.format(**r)
                                                   for r in rows) + '</d>'
                        elif kind == 'csv':
                            data = 'y,x\n' + ''.join('{y},{x}\n'.format(**r) for r in rows)
                        else:
                            data = rows
                        values = [(x*y, x) if dest == 'tuple-list' else x*y
                                  for x, y in (r.values() for r in rows)
                                  if compare(x, -1) and y]
                        expected = sum(values) if dest == 'sum' else values
                        self.assertEqual(native(data), expected, (kind, dest, op, rows))

    def test_controls(self):
        log = self.compare('''
def filtered(rs):
    return sum(r['x'] for r in rs if r['x'] > 0)
def offset(rows):
    n = 2
    for row in rows:
        n += row['x']
    return n
def shadow(sum):
    return sum(r['x'] for r in sum)
def unusual(rows):
    return sum(r['x+y'] for r in rows)
def extra(rows):
    return sum((r['x'] for r in rows), start=9)
rows = [{'x': -1, 'x+y': 4}]
print(filtered(rows), offset(rows), unusual(rows), extra(rows))
try:
    shadow(rows)
except TypeError:
    print('shadowed')
''')
        self.assertIn('filtered  Core dict -> sum | inferred x', log)
        self.assertEqual(log.count('inferred'), 1)


if __name__ == '__main__':
    unittest.main()
