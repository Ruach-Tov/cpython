"""Generate certified fixed-point multipliers for the binary64 experiment."""
from pathlib import Path
from fractions import Fraction

def floor_sum(n, a, b, m):
    """Sum floor((a*i+b)/m) for 0 <= i < n by Euclidean reduction."""
    total=0
    while True:
        q,a=divmod(a,m)
        total+=n*(n-1)//2*q
        q,b=divmod(b,m)
        total+=n*q
        n,b=divmod(a*n+b,m)
        if n==0:return total
        a,m=m,a

def multiplier(e,q):
    # v ranges over 4*significand and both midpoint numerators.
    n=1<<56
    unit=1<<124
    x=Fraction(2)**e/Fraction(10)**q
    a,b=x.as_integer_ratio()
    upper=(a*unit+b-1)//b
    lower=upper-1
    assert upper < 1<<128
    # Each floor from upper is >= the exact floor. Equal sums imply
    # equality at every v. Likewise for ceilings from lower.
    assert floor_sum(n,upper,0,unit)==floor_sum(n,a,0,b),(e,q,'floor')
    assert floor_sum(n,lower,unit-1,unit)==floor_sum(n,a,b-1,b),(e,q,'ceil')
    return upper

def generate():
    if not __debug__: raise RuntimeError("Run with assertions enabled")
    lines=[]
    for e in range(-1074,972):
        q=len(str(2**e))-1 if e>=0 else -len(str(2**-e))
        m=multiplier(e,q)
        lines.append('    {UINT64_C(0x%016x), UINT64_C(0x%016x), %d},' %
                     (m>>64,m%2**64,q))
    Path('decimalpowers.inc').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':generate()
