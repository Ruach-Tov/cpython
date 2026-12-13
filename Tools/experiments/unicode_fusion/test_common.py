import random, sys
from common import compose, render, eager, text, slices, table, value
import direct, stable

rng = random.Random(777)
alphabet = "abcd\x00\n\r\t\x1f\\\x7f\x80é中🐈&'<>\""
def string():
    return ''.join(rng.choices(alphabet, k=rng.randrange(100)))

def data(depth):
    if depth and rng.randrange(2):
        if rng.randrange(2):
            return {string():data(depth-1) for _ in range(rng.randrange(5))}
        return [data(depth-1) for _ in range(rng.randrange(6))]
    return rng.choice([None, True, False, string(), rng.randrange(-2**62,2**62),
                       rng.random(), -0., 1.e-310, 1.e300])

def check(plan):
    expected = eager(plan)
    actual = compose(plan, False)
    assert type(actual) is str and actual == expected, (plan,actual,expected)
    assert direct.read(actual) == stable.read(actual) == expected
    assert compose(plan, True) == expected.encode(), plan

check(())
for n in (0,1,2,7,8,9,16,17,63,64,65,256,4097,1000001):
    a = text('🐈') + value(['a'*n+'\n']*2) + slices(['[🐈]','x','']) + text('tail')
    check(a+a)
    check(table([(i,'a&') for i in range(min(100,n))]) + value(list(range(min(n,500)))))
for obj in [[],{},[1.0]*151, [1.125*i for i in range(1024)], [None,False]*150,
            {True:1, None:2,42:3},[2**63, -2**63], float('inf'), float('nan')]:
    for width in ['a','é','中','🐈']:
        check(text(width)+value(obj)+text('!')+value(obj))
for _ in range(2000):
    parts = [text(string()), slices(['['+string()+']' for _ in range(8)]),
             table([(i,string()) for i in range(6)]),value(data(4))]
    rng.shuffle(parts)
    check(sum(parts,())*rng.randint(1,3))

rows = [(1,'old')]
obj = {'a':[1]}
plan = text('A') + value(obj) + table(rows)
check(plan)
rows.append((2,'&'))
obj['a'].append('😀')
check(plan)
for p in [text('x')+value({'x':'\ud800'}),slices(['[\udfff]']),table([(3,'\ud800')])]:
    assert render(p) == eager(p)
    try:
        render(p,True)
    except UnicodeEncodeError as exc:
        assert exc.object == eager(p)
    else:
        raise AssertionError('surrogate accepted')
class Custom(list):
    pass
for p in [value(Custom([1])),value(10**80),table([(10**50,'abc')])]:
    assert render(p) == eager(p)
    assert render(p,True) == eager(p,True)
cycle = []
cycle.append(cycle)
try:
    render(plan + value(cycle))
except ValueError:
    pass
else:
    raise AssertionError('accepted cycle')
for invalid in [((0,1),), ((1,None),), ((4,['bad']),), ((),), ((2,[None]),)]:
    assert compose(plan+invalid,False) is None
refs = sys.getrefcount(obj)
for _ in range(200):
    assert compose(plan+value(cycle),True) is None
    check(plan)
assert sys.getrefcount(obj) == refs
print('Mixed plans, repeated groups, width, mutation, errors and reference counts passed')
for n in (16,17,31,32,33,64,127,128,129):
    for j in range(n):
        chars = [chr(rng.randint(65536,1114111)) for _ in range(n)]
        chars[j] = rng.choice(['\x00','a','é','猫','\n','"', chr(0xffff)])
        check(text('head')+slices(['['+''.join(chars)+']']*3)+value({'end':1}))
print('Dense mixed UTF-8 checks passed')
check(slices(['','x','[abc]']*100)+text('🐈')+value([0,1]))
check(slices(['','x','[abc]']*100)+text('tail'))
