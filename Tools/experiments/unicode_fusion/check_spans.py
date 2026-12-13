import random, sys, tracemalloc
from slices import part, finish
import direct, stable

rng = random.Random(401)
for i in range(5000):
    plan, expected = [], []
    for j in range(rng.randrange(8)):
        s = rng.choice(['x','☀','é','🐈','\0','\ud800']) * rng.randrange(400) + '🐈'
        a, b = sorted(rng.choices(range(-450,450), k=2))
        plan.append(part(s, a, b))
        expected.append(s[a:b])
    text = finish(tuple(plan))
    assert type(text) is str and text == ''.join(expected)
    assert direct.read(text) == text
    if '\ud800' not in text:
        assert stable.read(text) == text

for bad in [[], (1,), (('x',0,2),), (('a',-1,1),), (('y',0,2**100),), (('z',1,0),)]:
    try:
        finish(bad)
    except (TypeError, ValueError, OverflowError):
        pass
    else:
        raise AssertionError(bad)

for guarded in [False, True]:
    tracemalloc.start()
    source = 'x' * int(1048576)
    piece = part(source, 0, 10) if guarded else (source, 0, 10)
    del source
    current = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    assert finish((piece,)) == 'x'*10
    assert (current < 1024) == guarded
    print('guard', guarded, 'retained', current)
print('5000 plans and 6 invalid inputs passed')
