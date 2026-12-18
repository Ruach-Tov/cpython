"""Differential tests for the actual script recognizer and both output types."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SOURCE = Path(__file__).with_name('bench_html.py').read_text().split("if __name__")[0]


class RenderTests(unittest.TestCase):
    def compare(self, script):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, 'example.py')
            path.write_text(SOURCE + script, encoding='utf-8')
            for mode in ('off', 'on', 'explain'):
                run = subprocess.run([sys.executable, '-I', '-B', '-X', 'dev',
                                      '-X', 'weave=' + mode, path],
                                     text=True, capture_output=True, timeout=45)
                self.assertEqual(run.returncode, 0, run.stderr[-2000:])
                if mode == 'off':
                    expected = run.stdout
                self.assertEqual(run.stdout, expected)
                if mode != 'explain':
                    self.assertFalse(run.stderr, run.stderr)
            return run.stderr

    def test_spans(self):
        log = self.compare(r'''
import random
import sys
rng = random.Random(424)
assert '_weave_core.weave' not in sys.modules
for i in range(500):
    stream = io.StringIO(newline='')
    writer = csv.writer(stream)
    writer.writerow(['price','name','qty'])
    for j in range(rng.randrange(12)):
        name = ''.join(rng.choices("abc\r\n\t,<&>\x00'\"🌾é東", k=rng.randrange(60)))
        writer.writerow([rng.choice([2**62, -2**63, 17, -5]), name, rng.randrange(40)])
    data = stream.getvalue()
    print(page(data), repr(fragment(data)))
assert ('_weave_core.weave' in sys.modules) == (sys._xoptions['weave'] != 'off')
''')
        self.assertEqual(log.count('Core csv -> html-utf8 |'), 500)
        self.assertEqual(log.count('Core csv -> html |'), 500)

    def test_errors_and_guards(self):
        log = self.compare(r'''
def attempt(doc):
    try:
        print(page(doc))
    except Exception as exc:
        print(type(exc), exc.args)

for doc in ('', 'name,qty,price\r\n', 'name,qty,price\na,1,bad\n',
            'name,qty,price\na,17,1\nb,19,bad\n', 'name,qty,price\na,17,1\nb,19\n',
            'name,name,qty,price\na,b,18,3\n', 'name,qty,price\n\ud800,20,1\n',
            'name,qty,price\na,16,1_000\n', 'qty,price\n20,4\n',
            'name,qty,price\na,30,12345678912345678912345\n'):
    attempt(doc)
data = 'name,qty,price\n<,16,1\n'
attempt(data)
old = html.escape
html.escape = lambda value: 'custom'
attempt(data)
html.escape = old
csv.field_size_limit(3)
attempt(data)
''')
        self.assertIn('changed html.escape', log)
        self.assertIn('original Python', log)

    def test_controls(self):
        log = self.compare(r'''
def raw(doc):
    return ''.join(f'{r["name"]}' for r in csv.DictReader(io.StringIO(doc)))
def codec(doc):
    return ''.join(f'{html.escape(r["name"])}' for r in csv.DictReader(io.StringIO(doc))).encode('latin1')
def fmt(doc):
    return ''.join(f'{html.escape(r["name"]):>10}' for r in csv.DictReader(io.StringIO(doc)))
def shadow(html):
    return ''.join(f'{html.escape(r["name"])}' for r in csv.DictReader(io.StringIO(html)))
for fn in (raw, codec, fmt, shadow):
    try:
        print(fn("name\n&\n"))
    except AttributeError:
        print('shadowed')
''')
        self.assertNotIn('Core csv -> html', log)


if __name__ == '__main__':
    unittest.main()
