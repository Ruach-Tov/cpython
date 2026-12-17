"""End-to-end checks. SymPy 1.14, exact decimal schedules, warmed plans."""
from decimal import Decimal as D, ROUND_HALF_EVEN
from statistics import median
from time import process_time_ns
import os
import algebra
import expression_graph
from math_fixtures import fixtures

cent = D('.01')
rate = D('0.00375')
principal = D('250000.00')
payment = (principal*rate/(1-(1+rate)**-360)).quantize(cent,ROUND_HALF_EVEN)


def schedule(plan):
    balance = principal
    lines = ['month     payment    interest   principal      balance']
    for month in range(1,361):
        r = dict(p=str(balance),m=str(payment),r=str(rate))
        unrounded = D(plan(r)) if plan else balance-(payment-balance*rate)
        # Round closing balance, with a final payment clearing the remainder.
        closing = unrounded.quantize(cent,ROUND_HALF_EVEN)
        charge = payment-balance+closing
        paid = payment if month<360 else payment+closing
        if month==360:
            closing = D('0.00')
        lines.append(f'{month:5} {paid:11.2f} {charge:11.2f} {paid-charge:11.2f} {closing:12.2f}')
        balance = closing
    return '\n'.join(lines)


def compare(label,fn,plans,loops):
    assert fn(plans[0]) == fn(plans[1])
    cpus = sorted(os.sched_getaffinity(0))
    pairs,ratios = [],[]
    for cpu in cpus[:4]:
        os.sched_setaffinity(0,{cpu})
        block = []
        for trial in range(8):
            pair = []
            for p in plans[::(-1 if trial%2 else 1)]:
                start = process_time_ns()
                for _ in range(loops):
                    fn(p)
                pair.append((process_time_ns()-start)/loops/1000)
            if trial%2:
                pair.reverse()
            pairs.append(pair)
            block.append(pair[0]/pair[1])
        ratios.append(median(block))
    os.sched_setaffinity(0,cpus)
    print(label,*[round(median(col),2) for col in zip(*pairs)],
          *[round(f(ratios),3) for f in (median,min,max)],sep=',')


def plans(expr,sink):
    return [m.compile_numeric(expr,policy='exact',destination=sink)
            for m in (algebra,expression_graph)]


if __name__ == '__main__':
    import sympy as sp
    print('case,before_us,after_us,ratio,min_cpu,max_cpu')
    amort = plans('float(p)-(float(m)-float(p)*float(r))','str')
    assert schedule(amort[1]) == schedule(None)
    compare('360 monthly rows',schedule,amort,5)
    for name,expr,sink,rows,*_ in fixtures(True):
        if name=='Bareiss 3x3':
            det = plans(expr,sink)[1]
            for row in rows:
                matrix = sp.Matrix(3,3,[int(row[k]) for k in 'abcdefghi'])
                assert sp.Rational(det(row)) == matrix.det(method='bareiss')
        if name=='symbolic coefficient':
            z = sp.Symbol('z')
            def polynomials(p):
                return [sp.Poly.from_list([1,0,-sp.Rational(p(r))],z,domain=sp.QQ)
                        for r in rows[:32]]
            coef = plans(expr,sink)
            for r,poly in zip(rows,polynomials(coef[1])):
                a,b,c = (int(r[k]) for k in 'abc')
                assert poly.eval(sp.Rational(a,b)+c)==0
            compare('32 SymPy polynomials',polynomials,coef,4)
