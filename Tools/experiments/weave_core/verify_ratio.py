"""Coverage of a variable radix and differential checks for scaled ratios."""
from collections import Counter
from fractions import Fraction
from functools import cache
from math import prod
from pathlib import Path
import random

from verify_decimal import outcome
from bench_ratio import compile_pair
from ratio_plan import compile_numeric, old, new


@cache
def minimum_multipliers(d):
    # For d | b**k, each prime p in d needs ceil(v_p(d)/k)
    # copies in b. Any larger b also increases the required coefficient.
    factors = []
    for p in range(2, 65536):
        if p*p > d:
            break
        power = 0
        while d % p == 0:
            power += 1
            d //= p
        if power:
            factors.append((p,power))
    if d > 65535:
        return ()
    if d > 1:
        factors.append((d,1))
    result = []
    for k in range(1, min(512,max(a for _,a in factors))+1):
        b = prod(p**((a+k-1)//k) for p,a in factors)
        if b <= 65535:
            result.append(b**k)
    return result


def radix_fit(q):
    # Called only on nonintegral quotients. Permit a fresh base at every op.
    n,d = q.numerator,q.denominator
    assert d > 1
    return any(-2**63 <= n*(v//d) < 2**63 for v in minimum_multipliers(d))


def coverage():
    a,b = compile_pair('float(x)/float(y)','rational')
    path = Path(__file__).resolve().parents[3]/'Lib/test/decimaltestdata/divide.decTest'
    counts = Counter()
    for line in path.read_text().splitlines():
        fields = line.split()
        if len(fields)<5 or fields[1].lower()!='divide' or fields[4]!='->' or fields[0].startswith('--'):
            continue
        x,y = (s.strip("'") for s in fields[2:4])
        try:
            if any('e' in s.lower() and abs(int(s.lower().split('e')[1]))>4096 for s in (x,y)):
                continue
            q = Fraction(x)/Fraction(y)
        except (ValueError, ZeroDivisionError):
            continue
        row = dict(x=x,y=y)
        assert a(row)==b(row)==q
        if a.probe(row)[:2] != ('promote',2):
            continue
        if q.denominator == 1:
            counts['integer'] += 1
            continue
        counts[radix_fit(q), b.probe(row)[0]=='boundary'] += 1
    print('division misses (radix fit, scaled ratio arithmetic completed)',counts)
    for n in (1,2,3,6,10,15,18):
        mixed = compile_numeric('float(x)/float(y)+float(z)',destination='rational')
        r = dict(x='1',y='3',z=f'1e-{n}')
        power = dict(x='1',y=str(3**n))
        print(n, [(radix_fit(p(row)), p.probe(row)[0]=='boundary')
                  for p,row in [(mixed,r),(b,power)]])


def check():
    assert type(compile_numeric('float(x)*float(y)+float(z)')) is old.Numeric
    q = 'float(x)/float(y)'
    assert type(compile_numeric(q)) is new.Numeric
    assert compile_numeric(q+'*float(y)', destination='json')(dict(x='1',y='3'))=='1.0'
    assert outcome(compile_numeric(q,destination='json'),dict(x='1',y='3'))[0] is ValueError
    assert compile_numeric(q+'/float(z)')(dict(x='1',y='3',z='65537'))=='1/196611'
    rng = random.Random(195)
    edge = ['-0','0','-9223372036854775808','9223372036854775807',
            '1e-512','1e512','65537','65533','3','-3','1','7','11','1e-18']
    count = 0
    for op in '+-*/':
        expr = f'float(x)/float(y){op}(float(z)/float(w))'
        plans = [compile_pair(expr,s)[1] for s in sorted(new.SINKS)]
        for _ in range(1500):
            r = {k:rng.choice(edge) if rng.randrange(2) else str(rng.randint(-999,999))
                 for k in 'xyzw'}
            for p in plans:
                assert outcome(p,r) == outcome(p.reference,r), (r,op,p.destination)
                count += 1
    print(count,'two-ratio comparisons passed')


if __name__ == '__main__':
    coverage()
    check()
