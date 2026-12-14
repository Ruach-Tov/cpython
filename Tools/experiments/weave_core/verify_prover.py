"""Check the abstract domain, native programs and observable replay behavior."""
import random
from unittest import TestCase
import _unified
import weave
from fixtures import documents, render
from prover import Text, CHECK
from unified import LOAD, SUM, ZERO

raises = TestCase().assertRaises
rng = random.Random(147)
hi = 2**63 - 1
lo = -2**63
expr = 'quantity*price-price*quantity'
p = weave.compile(expr)
assert p.projection.proof.validation_only == (('quantity',), ('price',))
assert 'CHECK price' in weave.explain(p)
assert 'Constant row' in weave.explain(p.bind('csv', 'json'))
square = weave.compile('quantity*quantity').projection.proof.result
assert square.bounds == (0, lo**2)
assert square.decimal().excludes('-\n\x1b"&,')
assert (square.decimal() + Text.constant('£')).width == 1
assert (square.decimal() + Text.constant('雪')).width == 2
assert (square.decimal() + Text.constant('🕯')).width == 4
assert not (square.decimal() + Text.constant('\x1b')).excludes('\x1b')
# CHECK must be a prefix, bounded by the available slots and followed by a value.
plan = p.projection.plan
for words in [(CHECK,32, LOAD,0, SUM,0), (CHECK,0, CHECK,1),
              (LOAD,0, CHECK,1, SUM,0), (LOAD,0, SUM,0, CHECK,1),
              (CHECK,0, ZERO,0, SUM,0)]:
    with raises(ValueError):
        _unified.compile(plan.edges, bytes(words), -1, True, plan.roots, plan.graph)

for dest in weave.DESTINATIONS:
    for src, bad in [('dict',[dict(quantity=2)]),
                     ('json','[{"quantity":2}]'),
                     ('csv','quantity,price\n2,bad\n'),
                     ('xml','<data><row><quantity>2</quantity></row></data>')]:
        b = p.bind(src,dest)
        assert b.native(bad) is NotImplemented
        with raises((KeyError, ValueError, TypeError)) as got:
            b(bad)
        with raises(type(got.exception)) as ref:
            b.replay(bad)
        assert ref.exception.args == got.exception.args
    b = p.bind('dict', dest)
    calls = []
    class Probe:
        def __init__(self, name):
            self.name = name
        def __int__(self):
            calls.append(self.name)
            return 5
    data = [dict(quantity=Probe('q'),price=Probe('p'))]
    assert b.native(data) is NotImplemented and not calls
    assert b(data) == render(dest,[0]) and calls == ['q','p']
    assert b([dict(quantity=hi+1,price=hi)]) == render(dest,[0])
    assert p.bind('json',dest).native('[{"quantity":2,"price":3,"price":null}]') is NotImplemented

def tree(depth):
    if not depth:
        return rng.choice(['quantity','price','0'])
    a = tree(depth-1)
    b = a if rng.randrange(4) == 0 else tree(depth-1)
    return '(' + a + rng.choice('+-*') + b + ')'

cases = [expr, '0*quantity+price', 'quantity*(price-price)',
         '(quantity+price)-(price+quantity)', 'quantity+(price-price)',
         'quantity*price-price*quantity+quantity*price', 'quantity*quantity-price*price']
cases += ['quantity+(' + tree(3) + ')-quantity' for _ in range(100)]
values = [lo,hi,-2,-1,0,1,2,10**12]
rows = [dict(quantity=x, price=y) if x%2 else dict(price=y, quantity=x)
        for x in values for y in values]
docs = documents(rows)
count = 0
for i, formula in enumerate(cases):
    label = ('net,"£"','雪','🕯','a\nb')[i%4]
    core = weave.compile(formula, label=label)
    fact = core.projection.proof.result
    text = fact.decimal()
    # Closed grammar generated above, evaluated independently of the IR.
    fn = eval('lambda quantity, price: '+formula, {'__builtins__': {}})
    expected = [fn(**r) for r in rows]
    for v in expected:
        assert fact.bounds[0] <= v <= fact.bounds[1]
        assert fact.truth is None or fact.truth == bool(v)
        assert set(str(v)) <= text.alphabet
        assert text.length[0] <= len(str(v)) <= text.length[1]
    for d in weave.DESTINATIONS:
        ref = render(d,expected,label)
        for s,data in docs.items():
            b = core.bind(s,d)
            assert b.program is core.program and b.proof is core.proof
            if s == 'dict' and d in ('csv','json'):
                row = b.row_text()
                for v in expected:
                    actual = render(d, [v], label)
                    if d == 'json':
                        actual = actual[1:-1]
                    else:
                        actual = actual[len(render(d, [], label)):]
                    assert set(actual) <= row.alphabet
                    assert row.length[0] <= len(actual) <= row.length[1]
                    assert row.literal is None or row.literal == actual
            result = b.native(data)
            assert result == ref, (formula,s,d,result)
            if d == 'array':
                assert bytes(result) == bytes(ref)
            count += 1
print(count, 'native prover comparisons plus abstract facts, guards and replay passed')
