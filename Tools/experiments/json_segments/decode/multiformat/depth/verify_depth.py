"""Parser isolation, event forwarding, error ordering and target checks."""
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

import _elementtree
import weave

assert Path(weave.__file__).resolve() == Path('weave.py').resolve()
assert Path(_elementtree.__file__).resolve().parent == Path(sys.argv[1]).resolve()


class Events:
    def __init__(self):
        self.names = []

    def end(self, name):
        self.names.append(name)
        return len(self.names)

    def close(self):
        return self.names


text = '<r xmlns="u"><a><b/></a><c/></r>'
normal = ET.XMLParser(target=Events())
depth = ET.XMLParser(target=Events())
depth._omit_end_names()
queue = []
depth._setevents(queue, ['end'])
for ch in text:
    depth.feed(ch)
    normal.feed(ch)
assert normal.close() == ['{u}b', '{u}a', '{u}c', '{u}r']
assert depth.close() == [None]*4
assert queue == [('end', i) for i in range(1,5)]


class Broken(Events):
    def end(self, name):
        assert name is None
        raise RuntimeError('callback error')


p = ET.XMLParser(target=Broken())
p._omit_end_names()
try:
    p.feed('<a/>')
    p.close()
except RuntimeError as exc:
    assert str(exc) == 'callback error'
else:
    raise AssertionError


def error(doc, omit):
    parser = ET.XMLParser(target=Events())
    if omit:
        parser._omit_end_names()
    try:
        ET.fromstring(doc, parser=parser)
    except ET.ParseError as exc:
        return exc.code, exc.position, str(exc)
    raise AssertionError(doc)


for doc in ('<a><b></a>', '<r><x/></z>', '<r><x/>', '<r>&bad;</r>', '<r/> junk'):
    assert error(doc, True) == error(doc, False)

target = weave.native.xml_target('row','a','b',weave.compile_sum(),True)
for args in [(), ('x',), (1,{}), ('x',[]), ('x',{},None)]:
    try:
        target.start(*args)
    except TypeError:
        continue
    raise AssertionError(args)
target.start('root', {})
target.end(None)
assert target.close() == 0

# Confirm that the public binding opts in, and tolerates a stock parser.
original = ET.XMLParser
calls = []
class Spy(original):
    def _omit_end_names(self):
        calls.append(1)
        return super()._omit_end_names()


class Stock:
    def __init__(self, **kw):
        self.inner = original(**kw)
    def feed(self, text):
        self.inner.feed(text)
    def close(self):
        return self.inner.close()


try:
    for impl in (Spy, Stock):
        ET.XMLParser = impl
        run = weave.bind(weave.compile_sum(), 'xml_children','a','b')
        assert run('<r><row><a>4</a><b>5</b></row></r>') == 20
finally:
    ET.XMLParser = original
assert calls == [1]
print('depth checks passed')
