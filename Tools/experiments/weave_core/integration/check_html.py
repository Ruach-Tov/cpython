"""Differential tests for the actual script recognizer and both output types."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SOURCE = Path(__file__).with_name('bench_html.py').read_text().split("if __name__")[0]


SOURCES = Path(__file__).with_name('bench_sources.py').read_text().split("if __name__")[0]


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

    def test_shared_renderers(self):
        log = self.compare(SOURCES + r'''
import random
rng = random.Random(912)
for i in range(250):
    rows = [dict(name=''.join(rng.choices("abc,<&>'\"🌾é東", k=rng.randrange(35))),
                 q=rng.randrange(32), price=rng.choice([-2**63, 7, 2**62]))
            for _ in range(rng.randrange(10))]
    c, j, x = documents(rows, bool(i % 2))
    a, b, d = csv_page(c), json_page(j), xml_page(x)
    assert type(a) is type(b) is type(d) is bytes and a == b == d
    t, u = json_text(j), xml_text(x)
    assert type(t) is type(u) is str and t == u
    print(a, repr(t))
''')
        for src in ('json', 'xml'):
            for dest in ('html', 'html-utf8'):
                self.assertEqual(log.count(f'Core {src} -> {dest} |'), 250, src)

    def test_source_semantics(self):
        log = self.compare(SOURCES + r'''
def attempt(fn, doc):
    try:
        print(repr(fn(doc)))
    except Exception as exc:
        print(type(exc).__name__, exc.args)
for doc in ('[{"q":17,"price":2,"name":"first","name":"last"}]',
            '[{"q":17,"price":2,"name":"first","name":false}]',
            '[{"q":17,"price":2,"name":"a","q":1}, {"q":0}]',
            '[{"q":17,"price":2,"name":"\\u003c"}]',
            '[{"q":17,"price":2,"name":"\ud800"}]',
            '[{"q":17,"price":2,"name":"a"},', '[{"q":17}]'):
    attempt(json_page, doc)
attempt(json_text, '[{"name":"\ud800"}]')
for child in ('<name/>', '<name>A&amp;<![CDATA[>]]>B</name><name>lost</name>',
              '<name>first<x/>tail</name>', '', '<name>bad', '<name>🌾</name>'):
    attempt(xml_page, '<d><row q="20"><price>8</price>'+child+'</row></d>')
attempt(xml_page, '<d><row q="0"/><row q="17"><name>ok</name><price>8</price></row></d>')
attempt(xml_text, '<d><row name="a&amp;b"/><row/></d>')
attempt(xml_text, '<d><row name="a&amp;b"/></d>trailing')
attempt(xml_text, '<d><row name="&quot; &lt;"/></d>')
print(xml_page('<d><row q="17"><name>' + 'a&amp;'*10000 + '</name><price>7</price></row></d>')[-14:])
html.escape = lambda s, quote=True: 'override'
print(json_text('[{"name":"a"}]'), xml_text('<d><row name="a"/></d>'))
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
