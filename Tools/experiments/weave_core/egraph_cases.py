"""Frozen integer kernels. Batch results use exact Weave text, including zero sign."""
import hashlib
from fractions import Fraction
from random import Random
from string import ascii_lowercase

import expression_graph as graph
from numeric_prover import Domain


def cases(held):
    big = 10**16+1
    # m is a negative unit, r and t are scaled rates / coordinates.
    # Each oracle is separate from the input program. Dict order binds arguments.
    if not held:
        yield ('cubic','a*x*x*x+b*x*x+c*x+d',
               dict(a=(1,99),b=(1,99),c=(1,99),d=(1,99),x=(1,100)),
               lambda a,b,c,d,x: ((a*x+b)*x+c)*x+d)
        yield ('exp3 times 6','s+s*x+h*x*x+x*x*x',
               dict(s=(6,6),h=(3,3),x=(1,100)),
               lambda s,h,x: (1+x+x**2/2+x**3/6)*6)
        # determinant of [[a,a],[b,c]] with a large repeated row entry.
        yield ('determinant','a*c+m*a*b',
               dict(a=(big,big),b=(9991,10400),c=(9991,10400),m=(-1,-1)),
               lambda a,b,c,m: a*(c-b))
        # Two monthly updates. r is gross interest in basis points, d=10000.
        yield ('mortgage times d^2','p*r*r+m*q*r*d+m*q*d*d',
               dict(p=(10000000,50000000),q=(60000,300000),r=(10015,10080),
                    d=(10000,10000),m=(-1,-1)),
               lambda p,q,r,d,m: ((p*r/d-q)*r/d-q)*d**2)
        yield ('quadratic Bezier times 10000','a*u*u+h*b*t*u+c*t*t',
               dict(a=(1,999),b=(1,999),c=(1,999),t=(1,99),u=(1,99),h=(2,2)),
               lambda a,b,c,t,u,h: (a*u+b*t)*u+(b*u+c*t)*t)
    else:
        # Sum of two updated cells, scaled by the pivot p.
        yield ('Gaussian row','p*b+m*a*c+p*d+m*a*e',
               dict(p=(big,big),a=(1,20),b=(9980,10200),c=(1,90),
                    d=(-10200,-9980),e=(1,90),m=(-1,-1)),
               lambda p,a,b,c,d,e,m: p*((b-a*c/p)+(d-a*e/p)))
        # Slope numerator for three observations, with centered integers.
        yield ('regression numerator','n*(a*x+b*y+c*z)+m*(a+b+c)*(x+y+z)',
               dict(a=(-500,500),b=(-500,500),c=(-500,500),x=(-90,90),
                    y=(-90,90),z=(-90,90),n=(3,3),m=(-1,-1)),
               lambda a,b,c,x,y,z,n,m: (a-b)*(x-y)+(b-c)*(y-z)+(a-c)*(x-z))
        yield ('SymPy expansion','a*x+a*y+b*x+b*y',
               dict(a=(big,big),b=(-big+1,-big+25),x=(9991,10400),y=(9991,10400)),
               lambda a,b,x,y: (a+b)*(x+y))


def fixtures(held):
    rng = Random(71193 if held else 92104)
    for name,formula,bounds,oracle in cases(held):
        source = ''.join(f'float({c})' if c in ascii_lowercase else c for c in formula)
        domains = {k:Domain(*v) for k,v in bounds.items()}
        rows = []
        for i in range(512):
            row = {k:str(rng.randint(*v)) for k,v in bounds.items()}
            if 'Bezier' in name:
                row['u'] = str(100-int(row['t']))
            rows.append(row)
        yield name,source,domains,rows,oracle


if __name__ == '__main__':
    for held in (False,True):
        for name,source,domains,rows,oracle in fixtures(held):
            p = graph.compile_numeric(source,policy='exact')
            digest = hashlib.sha256()
            for row in rows:
                expected = oracle(*(Fraction(v) for v in row.values()))
                result = p(row)
                assert Fraction(result)==expected and result==p.reference(row)
                digest.update(repr((source,tuple(row.items()),result)).encode())
            print(digest.hexdigest(), 'holdout' if held else 'development',name)
