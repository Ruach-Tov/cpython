"""Compare Weave and ordinary ElementTree, including fragmented numeric text."""
from pathlib import Path
import random
import sys
from xml.etree import ElementTree as ET

import _elementtree
import weave

assert Path(_elementtree.__file__).resolve().parent == Path(sys.argv[1]).resolve()
assert Path(weave.__file__).resolve() == Path('weave.py').resolve()
code = weave.compile_sum()
native = weave.bind(code, 'xml_children', 'a', 'b')
count = 0


def reference(text):
    return sum(int(r.findtext('a'))*int(r.findtext('b'))
               for r in ET.fromstring(text) if r.tag == 'row')


def outcome(fn, text):
    try:
        v = fn(text)
        return type(v), repr(v)
    except (ET.ParseError, TypeError, ValueError) as e:
        return type(e), str(e), getattr(e, 'position', None), getattr(e, 'code', None)


def parser(mode):
    target = weave.native.xml_target('row','a','b',code,True)
    p = ET.XMLParser(target=target)
    p._omit_end_names()
    p._select_attributes(())
    p._select_text(weave.native._TEXT_V1, mode)
    return p


def check(text):
    global count
    expected = outcome(reference, text)
    actual = outcome(native, text)
    assert actual == expected, (text[:200], expected, actual)
    count += 1


def split_all(text):
    global count
    expected = reference(text)
    for i in range(len(text)+1):
        for first, second in ((True,True), (False,False), (False,True), (True,False)):
            p = parser(first)
            p.feed(text[:i])
            p._select_text(weave.native._TEXT_V1, second)
            p.feed(text[i:])
            assert p.close() == expected, (i,first,second)
            count += 1


text = ('<r>猫<row><a>-&#49;2<![CDATA[3]]><!--x-->4</a>unused'
        '<unused>🐈</unused><b>+&#53;</b><b>9</b></row>'
        '<row><b>0</b><a>123456789012345678</a></row></r>')
for doc in (text, text.encode(), text.encode('utf-16')):
    check(doc)
    split_all(doc)
    p = parser(True)
    for i in range(len(doc)):
        p.feed(doc[i:i+1])
    assert p.close() == reference(doc)

for a in ('', '+', '-', '0', '-0', '-1', '++1', '1_', '1_2', '１２', ' 5 ', '5.1',
          'a', '1<z/>2', '<b/>23', '4<!-- comment -->7', '3<?p x?>2',
          '1234567890123456789', '7'*5000, '&bad;', '&#x0;', '&#xD800;', '1&#45;2'):
    check(f'<r><row><a>{a}</a><b>7</b></row></r>')
for bad in ['&bogus;', '&#x0;', '<z>', '</x>', ']]>', '\x00']:
    check('<r><row><a>bad</a><b>7</b><ignored>'+bad+'</ignored></row></r>')
check(b'<r><row><a>1</a><b>2</b><unused>\xff</unused></row></r>')
check('<!DOCTYPE r [<!ENTITY number "345">]><r><row><a>1&number;6</a><b>-7</b></row></r>')
check('<r><row><a>999999999999999999</a><b>999999999999999999</b></row></r>')
check('<r><row><a>1</a><b>2</b></row></r> junk')
rng = random.Random(881)
for i in range(1000):
    value = str(rng.randint(-10**17,10**17))
    a = ''.join(rng.choice((c, f'&#{ord(c)};', f'<![CDATA[{c}]]>')) for c in value)
    check(f'<r><row><b>{i%9}</b><x>42</x><a>{a}</a></row></r>')

p = ET.XMLParser()
for mode in (True, False, 1, None):
    try:
        p._select_text(weave.native._TEXT_V1, mode)
    except TypeError:
        pass
    else:
        raise AssertionError(mode)
p.feed('<r>abc<x/>def</r>')
root = p.close()
assert root.text == 'abc' and root[0].tail == 'def'


class Ordinary:
    def __init__(self):
        self.parts = []

    def data(self, text):
        assert type(text) is str
        self.parts.append(text)

    def close(self):
        return ''.join(self.parts)


ordinary = ET.XMLParser(target=Ordinary())
assert ET.fromstring('<r>猫&amp;<x/>4</r>',parser=ordinary) == '猫&4'
assert weave.bind(code, 'xml_attributes','a','b')(
    '<r><row a="3" b="4">ignored &amp; text</row></r>') == 12
assert weave.bind(code, 'xml_children','{x}a','{x}b',record='{x}row')(
    '<r xmlns="x"><row><a>3</a><b>4</b></row></r>') == 12
print(count, 'text comparisons passed')
