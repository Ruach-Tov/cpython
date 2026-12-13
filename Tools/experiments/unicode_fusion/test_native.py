"""Exercise both descriptor-free entry points, including failed appends."""
import random
import sys
from _common import native, page
from common import eager, text, slices, table, value
import direct, stable

rng = random.Random(341)
alphabet = 'hello&"<>\n\r\0é🐈猫'
def word():
    return ''.join(rng.choices(alphabet, k=rng.randrange(60)))

def check(fields, rows, obj):
    plan = text('A:')+slices(fields)+text('\n')+table(rows)+text('\n')+value(obj)
    expected = eager(plan)
    for binary in (False, True):
        target = expected.encode() if binary else expected
        result = page(binary, fields, rows, obj)
        assert result == target and type(result) is type(target)
        assert native(binary, b'tsthtj','A:',fields,'\n',rows,'\n',obj) == target
        if not binary:
            assert direct.read(result) == stable.read(result) == expected

for i in range(1000):
    fields = [word() for _ in range(rng.randrange(7))]
    rows = [(j-9,word()) for j in range(rng.randrange(25))]
    obj = {'x':[word(),rng.random(),None,True,i,False], 'items':fields}
    check(fields,rows,obj)
check([],[],{})
check(('x','[🐈]'),((1,'é'),),list(range(2048)))

x = {'test':[1.25,'hello',None]}
rows = [(i,'<a>') for i in range(19)]
parts = [(text('☀'),b't'),(value(x),b'j'),(table(rows),b'h'),(slices(['[x]']),b's')]
for count in [0,1,7,8,9,15,16,17,31,32,33,128,513]:
    entries = [parts[i%4] for i in range(count)]
    plan = sum((p for p,_ in entries),())
    ops = b''.join(op for _,op in entries)
    args = [item for _,item in plan]
    for binary in (False, True):
        assert native(binary,ops,*args) == eager(plan,binary)

cycle = []
cycle.append(cycle)
assert page(True,[],[],cycle) is None
assert page(True,['[\udfff]'],[],x) is None
assert page(False,['[\udfff]'],[],x).startswith('A:\udfff')
for invalid in [(), (True,), (False,b't'), (False,'t','abc'), (1,b'')]:
    try:
        native(*invalid)
    except TypeError:
        pass
    else:
        raise AssertionError('argument mismatch accepted')

ops = b'jh'*17
args = (x,rows)*17
refs = (sys.getrefcount(x),sys.getrefcount(rows),sys.getrefcount(rows[0]))
for i in range(200):
    binary = bool(i%2)
    assert native(binary,ops,*args) is not None
    # Fail before planning, then after row and numeric plans have been allocated.
    assert native(binary,ops+b's',*args,None) is None
    assert native(binary,ops+b'j',*args,cycle) is None
    assert native(binary,ops+b'h',*args,[(1,None)]) is None
    try:
        native(binary,ops+b'?',*args,None)
    except ValueError:
        pass
    else:
        raise AssertionError('invalid opcode accepted')
assert refs == (sys.getrefcount(x),sys.getrefcount(rows),sys.getrefcount(rows[0]))
print('1000 mixed pages, ABI readers, growth, partial failures and ownership passed')
