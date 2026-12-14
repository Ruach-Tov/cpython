"""Compare projected openings with ordinary ElementTree on the same XML."""
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

import _elementtree
import weave

assert Path(_elementtree.__file__).resolve().parent == Path(sys.argv[1]).resolve()
code = weave.compile_sum()
checks = 0


def outcome(f):
    try:
        return f()
    except (ET.ParseError, ValueError, TypeError, KeyError) as e:
        return type(e), str(e), getattr(e, 'position', None), getattr(e, 'code', None)


def check(doc, record='row', left='a', right='b', children=True):
    global checks
    kind = 'xml_children' if children else 'xml_attributes'
    fn = weave.bind(code, kind, left, right, record=record)

    def read(row, name):
        if children:
            return int(next((c.text or '' for c in row if c.tag == name), None))
        return int(row.attrib[name])

    expected = outcome(lambda: sum(read(row, left)*read(row, right)
                                   for row in ET.fromstring(doc) if row.tag == record))
    actual = outcome(lambda: fn(doc))
    assert actual == expected, (doc, actual, expected)
    checks += 1


for name in ['row', 'Row', 'row2', 'α', '猫', 'rów', 'ro\u0301w']:
    for child in ['a', 'b', 'aa', 'α', '猫', 'row']:
        doc = (f'<root><{name}><{child}>9</{child}><skip><a>7</a></skip>'
               f'<a>2</a><b>3</b></{name}></root>')
        check(doc)
        check(doc, name, child)
        check(doc, name, child, child)
        check(doc, name+'\0suffix')
        check(doc, name, child+'\0')
        check(doc, name, '\ud800')
        check(doc, '\ud800')
        check(f'<r><{name} a="5" b="3"/></r>', name, children=False)

for inner in ['<a>12<x/>9</a><b>4</b>', '<x><a>1</a></x><b>2</b>',
              '<a>bad</a><b>4</b></row><ignored></wrong>',
              '<a>8</a><b>5</b><x>&unknown;</x>', '<x q="1" q="2"/>',
              '<row><a>5</a></row><a>2</a><b>3</b>', '<x:y/>']:
    check('<root><row>'+inner+'</row></root>')

doc = ('<r xmlns:p="urn:猫" xmlns:q="urn:猫"><p:row><q:a>2</q:a>'
       '<a>9</a><q:b>7</q:b></p:row></r>')
names = ('{urn:猫}row', '{urn:猫}a', '{urn:猫}b')
check(doc, *names)
check(doc, names[0], 'a', names[2])
check(doc, names[0], 'urn:猫}a', names[2])
check('<r xmlns="urn:猫"><row><a>2</a><b>7</b></row></r>', *names)


class Sub(str):
    pass


def rejected(p, value, error=TypeError):
    try:
        p._select_start_names(value)
    except error:
        return
    raise AssertionError(value)


rejected(ET.XMLParser(), names)
for encoding in ('utf-8', 'utf-16'):
    data = doc.encode(encoding)
    for i in range(len(data)+1):
        target = weave.native.xml_target(*names, code, True)
        p = ET.XMLParser(target=target)
        rejected(p, names)
        p._select_text(weave.native._TEXT_V1, True)
        p._omit_end_names()
        p._select_start_names(tuple(list(names)))
        rejected(p, list(names))
        rejected(p, (Sub('row'),))
        rejected(p, ('a', 1))
        rejected(p, ('a', '\ud800'), UnicodeEncodeError)
        p.feed(data[:i])
        p.feed(data[i:])
        assert p.close() == 14
        checks += 1
print(checks, 'opening name checks passed')
