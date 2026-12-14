"""Exercise selection independently of the sum and compare with full events."""
import gc
from pathlib import Path
import random
import sys
from xml.etree import ElementTree as ET
import _elementtree
import weave

assert Path(_elementtree.__file__).resolve().parent == Path(sys.argv[1]).resolve()
assert Path(weave.__file__).resolve() == Path('weave.py').resolve()


class Events:
    def __init__(self):
        self.rows = []

    def start(self, tag, attrs):
        self.rows.append((tag, tuple(attrs.items())))

    def close(self):
        return self.rows


def scan(text, names=None):
    parser = ET.XMLParser(target=Events())
    if names is not None:
        parser._select_attributes(names)
    try:
        for pos in range(0, len(text), 7):
            parser.feed(text[pos:pos+7])
        return parser.close()
    except ET.ParseError as exc:
        return exc.code, exc.position, str(exc)


count = 0


def check(text, names):
    global count
    full = scan(text)
    if isinstance(full, list):
        full = [(t, tuple((k,v) for k,v in a if k in names)) for t,a in full]
    assert scan(text, names) == full, (text, names)
    count += 1


sample = ('<r xmlns:p="urn:x" xmlns="urn:y" xml:lang="en" a="8">'
          '<child p:a="2" a="7" b="&#49;2" 猫="😀" /></r>')
for names in [(), ('a',), ('{urn:x}a','猫'), ('猫','猫'), ('a','b'),
              ('urn:x}a','a\0b'), ('{http://www.w3.org/XML/1998/namespace}lang',)]:
    check(sample, names)
    check(sample.encode(), names)
    check(sample.encode('utf-16'), names)
for text in ['<r a="5" a="6"/>', '<r b="&bogus;"/>', '<r x="unfinished>',
             '<r a="1" z="x<y"/>', '<r p:x="u"/>', '<r a="3"><a></r>',
             '<r xmlns:x="u" xmlns:y="u" x:t="1" y:t="2"/>',
             b'<r a="5" b="\xff"/>']:
    for names in [(), ('other',), ('a',)]:
        assert isinstance(scan(text), tuple)
        check(text, names)
check('<!DOCTYPE r [<!ATTLIST r a CDATA "7">]><r b="2"/>', ('a',))
rng = random.Random(269)
pool = ['a','b','aa','猫','café']+[f'n{i}' for i in range(64)]
for i in range(1000):
    keys = rng.sample(pool, rng.randrange(65))
    pairs = ''.join(f' {k}="{i}&amp;猫"' for k in keys)
    check(f'<r{pairs}><x{pairs}/></r>', tuple(rng.choices(pool,k=i%6)))

p = ET.XMLParser(target=Events())
q = ET.XMLParser(target=Events())
p._select_attributes(('a',))
for bad in [['b'], ('b', 1), None]:
    try:
        p._select_attributes(bad)
    except TypeError:
        pass
    else:
        raise AssertionError
p.feed('<r a="1" b="2">')
q.feed('<r a="1" b="2"/>')
p._select_attributes(('b',))
gc.collect()
p.feed('<x a="3" b="4"/></r>')
assert p.close() == [('r', (('a','1'),)), ('x', (('b','4'),))]
assert q.close() == [('r', (('a','1'),('b','2')))]

def total(a,b,text):
    return weave.bind(weave.compile_sum(), 'xml_attributes', a, b)(text)


assert total('a','{u}a','<r xmlns:x="u"><row x:a="6" a="7" b="3"/></r>') == 42
assert total('猫','猫','<r><row 猫="9"/></r>') == 81
try:
    total('\ud800','b','<r><row a="2" b="4"/></r>')
except KeyError as exc:
    assert exc.args == ('\ud800',)
else:
    raise AssertionError
try:
    total('a','b','<r><row a="foo" b="bad"/><row ignored="&unknown;"/></r>')
except ET.ParseError:
    pass
else:
    raise AssertionError
print(count, 'attribute comparisons passed')
