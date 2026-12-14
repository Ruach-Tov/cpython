"""Exercise native structural callbacks independently of the binding fallback."""
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

import _elementtree
import weave

assert Path(_elementtree.__file__).resolve().parent == Path(sys.argv[1]).resolve()
code = weave.compile_sum()
native = weave.native
count = 0


def parser(children, names, events=True):
    target = native.xml_target(*names, code, children)
    p = ET.XMLParser(target=target)
    p._select_text(native._TEXT_V1, True)
    if events:
        p._select_events(native._EVENTS_V1)
    return p


def rejected(p, api, error):
    try:
        p._select_events(api)
    except error:
        return
    raise AssertionError(api)


names = ('row', 'a', 'b')
rejected(ET.XMLParser(), native._EVENTS_V1, TypeError)
rejected(ET.XMLParser(target=native.xml_target(*names, code, True)), native._EVENTS_V1, TypeError)
p = parser(True, names, False)
rejected(p, native._TEXT_V1, ValueError)
assert ET.fromstring('<r><row><a>3</a><b>9</b></row></r>', parser=p) == 27
rejected(parser(False, ('row', 'a', '\ud800'), False), native._EVENTS_V1, UnicodeEncodeError)

for children, doc, selectors, result in [
    (True, '<r><row><a>3</a><a>9</a><b>4</b></row></r>', names, 12),
    (True, '<r><row><row>-5</row></row></r>', ('row',)*3, 25),
    (False, '<r><row row="7"/></r>', ('row',)*3, 49),
    (False, '<r><row b="&#43;4" a="-&#51;"/></r>', names, -12),
    (True, '<r><x><row><a>6</a></row></x><row><a>2</a><b>7</b></row></r>', names, 14),
    (False, '<r xmlns:n="urn:猫"><n:row a="8" n:a="3" n:b="7"/></r>',
     ('{urn:猫}row', '{urn:猫}a', '{urn:猫}b'), 21),
    (True, '<r xmlns="urn:猫"><row><a>4</a><b>8</b></row></r>',
     ('{urn:猫}row', '{urn:猫}a', '{urn:猫}b'), 32),
]:
    for encoding in ('utf-8', 'utf-16'):
        data = doc.encode(encoding)
        for i in range(len(data)+1):
            p = parser(children, selectors)
            events = []
            p._setevents(events, ('start', 'end'))
            p.feed(data[:i])
            p.feed(data[i:])
            assert p.close() == result
            q = ET.XMLPullParser(('start', 'end'))
            q.feed(doc)
            q.close()
            assert events == [(name, None) for name, _ in q.read_events()]
            count += 1


def outcome(fn):
    try:
        return fn()
    except (ValueError, TypeError, KeyError, ET.ParseError) as e:
        return type(e), str(e), getattr(e, 'position', None), getattr(e, 'code', None)


for children in (False, True):
    kind = 'xml_children' if children else 'xml_attributes'
    fn = weave.bind(code, kind, 'a', 'b')
    for value in ('', '2', '2_3', '４', ' 6 ', '+', '9'*80, '1<x/>5', 'bad', '&unknown;'):
        for suffix in ('</r>', '<skip></bad>', '<x a="1" a="2"/></r>'):
            row = (f'<row><a>{value}</a><b>2</b></row>' if children else
                   f'<row a="{value}" b="2"/>')
            doc = '<r>'+row+suffix

            def reference():
                root = ET.fromstring(doc)
                row = root[0]
                read = row.findtext if children else row.attrib.__getitem__
                return int(read('a')) * int(read('b'))

            assert outcome(lambda: fn(doc)) == outcome(reference), doc
            count += 1
print(count, 'structural event checks passed')
