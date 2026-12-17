"""Independent step oracles for fixed-point affine scans and rendering."""
from fractions import Fraction as F
from random import Random
from unittest import TestCase

from bench_recurrence import printer
from recurrence import bind, Scan, _affine_scan

raises = TestCase().assertRaises


def check(plan, start, n, step):
    x = start
    expected = []
    for i in range(n):
        x = round(step(x))
        expected.append(x)
    assert list(plan.states(start, n)) == expected
    columns = ((1, 0, 1, 0), (8, 1, -1, 17))
    actual = plan.render(start, n, columns)
    assert actual == plan.render(start, n, columns, native=False)
    return n


def run():
    assert _affine_scan is not None
    total = 0
    # The reference equations below operate in integer ticks.
    for name, expr, fields, places, start, formula in [
        ('savings', 'float(deposit)+float(x)*(float(rate)+float(one))',
         dict(deposit='5.50', rate='.0025', one='1'), 2, 10000,
         lambda x: F(401, 400)*x + 550),
        ('decay', 'float(x)/float(divisor)', dict(divisor='1.5'),
         3, 250001, lambda x: F(2*x, 3)),
        ('filter', 'float(x)+float(k)*(float(target)-float(x))',
         dict(k='.125', target='-4.25'), 2, 991, lambda x: x + F(-425-x, 8)),
        ('reflection', 'float(offset)-float(x)', dict(offset='7'),
         0, -19, lambda x: 7-x),
        ('cancellation', '(float(x)-float(x))*float(x)', {}, 0, 42, lambda x: 0),
    ]:
        plan = bind(expr, 'x', fields, places=places)
        total += check(plan, start, 360, formula)
        print(name, plan.coefficients)
    # Rounding the final result only would turn 5/2/2/2 into 1.
    half = bind('float(x)/float(d)', 'x', {'d': '2'}, places=0)
    assert list(half.states(5, 3)) == [2, 1, 0]
    for start in range(-21, 22):
        total += check(half, start, 5, lambda x: F(x, 2))
    for expr in ('float(x)*float(x)', 'float(y)/float(x)',
                 'float(x)/float(y)', 'float(y)'):
        assert bind(expr, 'x', dict(y='0')) is None
    with raises(ValueError):
        half.ticks('0.5')
    with raises(ValueError):
        half.render(1, 2, ((129, 0, 1, 0),))
    with raises(ValueError):
        _affine_scan.render(1, 0, 0, 2, 1, 2, 1, (), ())
    for value in (-(1 << 63), 2**63-1, 10**60):
        total += check(Scan(1, 0, 1, 18), value, 2, lambda x: x)
    total += check(Scan(2, 1, 1, 2), 2**60, 12, lambda x: 2*x+1)
    # Exercise overflow of a column only, with a representable state.
    assert Scan(1, 0, 1, 0).render(2**62, 1, ((1, 2, 0, 0),)) == '1 9223372036854775808'
    rng = Random(937)
    for i in range(1000):
        a, b, d = rng.randint(-99, 99), rng.randint(-999, 999), rng.randint(1, 100)
        places = rng.randrange(5)
        expr = '(float(a)*float(x)+float(b))/float(d)'
        plan = bind(expr, 'x', dict(a=str(a), b=str(b), d=str(d)), places=places)
        total += check(plan, rng.randint(-10000, 10000), rng.randrange(25),
                       lambda x: F(a*x + b*10**places, d))
    assert printer('graph')() == printer('decimal')() == printer('scan')()
    print(total, 'steps plus 360-row printer and guard checks passed')


if __name__ == '__main__':
    run()
