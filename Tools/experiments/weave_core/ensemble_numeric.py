"""Ordinary SymPy consumers of compiled Weave coefficients. Optional SymPy."""
from statistics import median
from time import process_time_ns
import sympy as sp
from weave import compile_numeric

x = sp.Symbol('x')
cases = [
    ('root', 'float(a)+float(b)', dict(a='0.1', b='0.2'),
     lambda c: sp.solve(x-c, x)[0], sp.Rational(3, 10)),
    ('integral', '(float(a)+float(b))-float(a)', dict(a='1e16', b='1'),
     lambda c: sp.integrate(c*x, (x,0,1)), sp.Rational(1, 2)),
    ('determinant', 'float(a)/float(b)', dict(a='1', b='3'),
     lambda c: sp.Matrix([[3,1],[1,c]]).det(), sp.Integer(0)),
    ('factor', 'float(a)*float(b)', dict(a='0.0000000000000001', b='10000000000000001'),
     lambda c: sp.factor(x**2-c**2), sp.factor(x**2-sp.Rational(10000000000000001,10**16)**2))
]
print('case,exact_verified,binary64_differs,exact_us,binary64_us')
for name, expr, row, run, expected in cases:
    exact = compile_numeric(expr, destination='rational', policy='exact')
    ordinary = compile_numeric(expr, destination='float64', policy='python')
    def consumer(plan):
        return run(sp.Rational(plan(row)))
    assert consumer(exact) == expected
    differs = consumer(ordinary) != expected
    assert differs
    times = {exact:[],ordinary:[]}
    for i in range(10):
        for plan in ((ordinary,exact) if i%2 else (exact,ordinary)):
            t = process_time_ns()
            for _ in range(10):
                consumer(plan)
            times[plan].append((process_time_ns()-t)/10000)
    print(name,True,differs,*(round(median(times[p]),2) for p in (exact,ordinary)),sep=',')
