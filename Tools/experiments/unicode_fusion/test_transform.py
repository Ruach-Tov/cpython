"""Exact Python oracles for fused transformations. Exercise native paths explicitly."""
import html
import json
import random
import sys
from _common import native, compose
from common import quoted, escaped_html, text, slices, table, value, render, eager
import direct, stable

rng = random.Random(5540)
checked = 0

def check(plan):
    global checked
    expected = eager(plan)
    ops = bytes(b'tshjqae'[op] for op, _ in plan)
    args = [arg for op, arg in plan if op < 4]
    actual = compose(plan, False)
    assert type(actual) is str and actual == expected, (ops, repr(actual)[:250],repr(expected)[:250])
    assert native(False,ops,*args) == expected
    assert direct.read(actual) == expected
    try:
        data = expected.encode()
    except UnicodeEncodeError as error:
        assert compose(plan,True) is None
        try:
            render(plan,True)
        except UnicodeEncodeError as got:
            assert error.args == got.args
        else:
            raise AssertionError('expected encoding error')
    else:
        assert stable.read(actual) == expected
        assert compose(plan,True) == native(True,ops,*args) == data
    checked += 1

def wrap(p,seq):
    for f in seq:
        p = (quoted if f=='q' else escaped_html)(p)
    return p

for n in [0,1,2,15,16,31,32,63,64,65,127,128,129,4096]:
    for ch in ['\0','\n','\r','\x1f','"',"'",'\\','&','<','>','\x7f','é','☀','🐈','\ud800']:
        for mode in ['q','a','qa','aq','qq','qqqqqqqq','qaqa']:
            check(wrap(text('x'*n+ch+'y'*n),mode))
for seq in ['q','a','qq','aa','aq','qa','qaqqqaqa','qqqqqqqq']:
    for x in ['', ''.join(map(chr,range(256))), '\udfff','\ud83d\udc08','A'*65536+'🐈']:
        check(wrap(text(x),seq))
    check(wrap((),seq))
    check(wrap(value({None:1,False:2,3.5:True,'quote"':[-2**63,2**64-1,1e-315,-0.,float('inf'),float('nan')]}),seq))
    check(wrap(table([(-sys.maxsize-1,"'&<🐈"),(sys.maxsize,'"\0')]),seq))

chars = 'abc🌍猫<&"\'\\\n\t\0\r\x1b>é'
def string():
    return ''.join(rng.choices(chars,k=rng.randrange(60)))

for _ in range(1500):
    obj = {string():[rng.uniform(-1.e40,1.e40),rng.randrange(-2**63,2**63),string(),None]}
    p = text(string())+table([(3,string()),(-1,string())])+value(obj)
    p = wrap(p, rng.choices('aq',k=rng.randrange(1,5)))
    p += slices(['','[abc]','[🐈]','['+string()+']'])+quoted(text(string()))
    check(text('prefix')+wrap(p,rng.choices('aq',k=rng.randrange(1,4)))+text('suffix'))
check(quoted(value([1.25]*3000))+escaped_html(value({1:'x&y'})))
check(quoted(text('a'*65536+'\n')+text('&'))*100)
assert native(False,b'qatee','<&') == json.dumps(html.escape('<&'))
assert native(False,b'aqtee','<&') == html.escape(json.dumps('<&'))
for ops in (b'e',b'q',b'aqe',b'qee'):
    try:
        native(False,ops)
    except ValueError:
        pass
    else:
        raise AssertionError('unbalanced transformation')
cycle = []
cycle.append(cycle)
for obj in [cycle,10**90]:
    plan = quoted(value(obj))
    assert compose(plan,False) is None
    if obj is cycle:
        try:
            render(plan)
        except ValueError:
            pass
        else:
            raise AssertionError('cycle accepted')
    else:
        assert render(plan) == eager(plan)
deep = wrap(text('"'), 'q'*9)
assert compose(deep,False) is None and render(deep) == eager(deep)
print(checked,'nested programs passed plus malformed inputs and fallback checks')
for c in ['\n','\r','\f','\b','\t','"',chr(92),'\x01','&','a','🐈']:
    for length in [63,64,65,127,128,129,1024]:
        s = c*length
        for seq in ['q','a','qa','qq']:
            check(wrap(slices(['['+s+']']) + text(s),seq) + text('猫'))
            check(wrap(slices(['['+s+']']),seq))
print(checked,'total including block and tail boundaries')
