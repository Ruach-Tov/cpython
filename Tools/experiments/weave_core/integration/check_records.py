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
        self.assertNotIn('inferred', log)


if __name__ == '__main__':
    unittest.main()
