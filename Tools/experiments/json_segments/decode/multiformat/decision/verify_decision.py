"""Differential tests, including partial records with out-of-order flags."""
import itertools
import json
from pathlib import Path
import random
import sys

import _json
import _unified
from unified import compile_plan

for mod in (_json, _unified):
    assert Path(mod.__file__).resolve().parent == Path(sys.argv[1]).resolve()
checks = 0
rng = random.Random(871)
names = 'abcde'
fields = {k:(k,) for k in names+'xyz'}
guards = ('a and (b or not c)', '(d or a) and e', 'not (a and b)', 'a and b')
p = compile_plan(fields, 'x', 'y+x', 'z', 'z', where=guards)


def expected(known):
    """Trace independently written Python conditions on every completion."""
    missing = set(names) - known.keys()
    need, may, wait, always = set('xyz'), set(), set(), set(range(4))
    for values in itertools.product((False, True), repeat=len(missing)):
        data = {**known, **dict(zip(sorted(missing), values))}

        def read(key):
            if key in missing:
                wait.add(key)
            return data[key]

        active = [read('a') and (read('b') or not read('c')),
                  (read('d') or read('a')) and read('e'),
                  not (read('a') and read('b')), read('a') and read('b')]
        used = set()
        for i, keys in enumerate(('x', 'yx', 'z', 'z')):
            if active[i]:
                used.update(keys)
            else:
                always.discard(i)
        need &= used
        may |= used

    def paths(items):
        return frozenset((k,) for k in items)
    return paths(need), paths(may-need), paths(wait), tuple(sorted(always))


for values in itertools.product((False, True, None), repeat=5):
    known = {k:v for k,v in zip(names, values) if v is not None}
    state = p.decide(known)
    assert (state.required, state.conditional, state.waiting, state.enabled) == expected(known)
    checks += 1

assert p.decide({}).required == {('z',)}
alias = compile_plan(fields, 'x', 'y', where=('a and b', 'a and b'))
assert alias.roots[0] == alias.roots[1] and len(alias.graph) == 6
assert not alias.decide({'b': False}).conditional
assert alias.decide({'b': False}).waiting == {('a',)}
assert not alias.decide({'a': False}).waiting
assert alias.json().native('[{"a":false}]') == (0,0)
assert alias.json().native('[{"b":false}]') is NotImplemented
try:
    alias.json()('[{"b":false}]')
except KeyError as e:
    assert e.args == ('a',)
else:
    raise AssertionError('missing earlier predicate must still raise')

for plan in (p, compile_plan(fields, 'x', 'y+x', 'z', 'z', where=guards, withdraw=False)):
    readers = [plan.json(), plan.csv(), plan.xml(), plan.xml(attributes=plan.paths)]
    for i in range(240):
        order = list(fields)
        rng.shuffle(order)
        docs = [[], [','.join(order)], [], []]
        totals = [0]*4
        for j in range(6):
            a,b,c,d,e = bits = [rng.randrange(2) for _ in names]
            x,y,z = vals = [rng.randrange(-200,200) for _ in 'xyz']
            active = [a and (b or not c), (d or a) and e, not (a and b), a and b]
            for k, value in enumerate((x,y+x,z,z)):
                if active[k]:
                    totals[k] += value
            row = dict(zip(names+'xyz', bits+vals))
            if not active[0] and not active[1]:
                row['x'] = 'invalid'
            if not active[1]:
                row['y'] = 'invalid'
            docs[0].append({k:row[k] for k in order})
            docs[1].append(','.join(str(row[k]) for k in order))
            docs[2].append('<row>'+''.join(f'<{k}>{row[k]}</{k}>' for k in order)+'</row>')
            docs[3].append('<row '+' '.join(f'{k}="{row[k]}"' for k in order)+'/>' )
        for binding, doc in zip(readers, (json.dumps(docs[0]), '\n'.join(docs[1]),
                                        '<r>'+''.join(docs[2])+'</r>', '<r>'+''.join(docs[3])+'</r>')):
            assert binding.native(doc) == binding.reference(doc) == tuple(totals), (doc, totals)
            checks += 1

# Replacing a prefix invalidates multiple tests and payloads in one step.
q = compile_plan(dict(a=('f','a'), b=('f','b'), x=('x',), y=('y',)),
                 'x', 'x+y', where=('a or b','not a and b'))
for _ in range(600):
    objects = [dict(a=rng.randrange(2), b=rng.randrange(2)) for i in range(4)]
    doc = '[{"f":%s,"x":-3,"f":%s,"y":2,"f":%s,"f":%s}]' % tuple(map(json.dumps, objects))
    f = objects[-1]
    expected_result = (-3 if f['a'] or f['b'] else 0, -1 if not f['a'] and f['b'] else 0)
    assert q.json().native(doc) == expected_result
    checks += 1
assert q.json().native('[{"f":{"a":true,"b":true},"x":1,"f":{}}]') is NotImplemented
assert q.json().native('[{"f":{"a":true},"x":3}]') == (3,0)
assert q.json().native('[{"f":{"a":false,"b":false},"x":7,"y":1,"f":{"a":false,"b":true}}]') == (7,8)

# More than five flags uses the general graph evaluator.
big = compile_plan({**fields, 'f': ('f',)}, 'x', 'y', where=('a and b and c', 'd or e or f'))
for values in itertools.product((False, True), repeat=6):
    doc = json.dumps([dict(zip('abcdefxy', (*values, 8, 13)))])
    assert big.json().native(doc) == (8 if all(values[:3]) else 0, 13 if any(values[3:]) else 0)
    checks += 1
assert big.json().native('[{"a":false,"d":true,"y":4}]') == (0,4)
assert compile_plan(fields, 'x', 'y', where=(None,'a')).json()('[{"a":false,"x":3}]') == (3,0)
assert compile_plan(fields, 'x*x', 'y', where=('a','b')).json()(
    '[{"a":false,"b":true,"x":9223372036854775807,"y":8}]') == (0,8)
assert compile_plan(fields, 'x*x', 'y', where=('a','b')).json()(
    '[{"a":true,"b":true,"x":9223372036854775807,"y":8}]') == (9223372036854775807**2,8)

for guard in ['x()', 'a.attr', 'a == b', 'unknown', ('a', 'b'), 'not ']:
    try:
        compile_plan(fields, 'x', where=guard)
    except ValueError:
        continue
    raise AssertionError(guard)
for root, graph in [(b'', b''), (b'\2', b''), (b'\2', b'\0\2\1'),
                    (b'\2', b'\0\0'), (b'\2', b'\xff\0\1'),
                    (b'\2', b'\0\0\1'*65)]:
    try:
        _unified.compile(((0,'a',0),), b'\1\0\5\0', -1, True, root, graph)
    except ValueError:
        continue
    raise AssertionError(graph)
print(checks, 'decision checks passed plus error, overflow, alias and validation assertions')

from sales import totals
assert totals.decide({'sold': False}).conditional == {('price',), ('quantity',)}
assert totals.decide({'sold': True}).required == {('price',)}
assert totals.json().native('[{"sold":true,"returned":false,"available":true,"price":3}]') == (3,0,0)
assert totals.csv().native('sold,returned,available,price,quantity\n0,1,1,3,7') == (0,3,7)
assert totals.xml().native('<r><row><sold>0</sold><returned>0</returned><available>1</available>'
                           '<quantity>7</quantity></row></r>') == (0,0,7)
for source in ['lambda a: b', 'lambda a: a()', 'lambda a=False: a',
               'lambda a: (a, a)', 'lambda *a: a', 'lambda a: a.value']:
    try:
        compile_plan(fields, 'x', where=source)
    except ValueError:
        continue
    raise AssertionError(source)
print('restricted decision lambda checks passed')
