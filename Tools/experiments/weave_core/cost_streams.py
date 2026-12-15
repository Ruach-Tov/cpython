"""Holdout streams for the cost policy. Freeze before setting thresholds."""
from random import Random

def streams():
    rng = Random(14032)
    # Balance of four scaled integer line items. The two offsets vary
    # independently, so a common conversion factor can be applied last.
    src = 'float(k)*float(a)+float(k)*float(b)+float(k)*float(c)+float(k)*float(d)'
    bounds = dict(k=(10**16+1,10**16+1),a=(9990,10010),b=(-10010,-9990),
                  c=(9990,10010),d=(-10010,-9990))
    easy = dict(k=str(10**16+1),a='10000',b='-10000',c='10000',d='-10000')
    rows = [{key:str(rng.randint(*v)) for key,v in bounds.items()} for _ in range(2048)]
    yield 'balance',src,bounds,rows
    yield 'late',src,bounds,[easy]*1024+rows[1024:]
    yield 'early',src,bounds,rows[:16]+[easy]*2032
    yield 'sparse',src,bounds,[r if rng.randrange(32)==0 else easy for r in rows]
    yield 'miss',src,bounds,[dict(r,k=str(10**16+3)) for r in rows]
    # A genuinely large result. Reassociation cannot keep it native.
    yield 'irreducible', 'float(k)*float(a)+float(b)',dict(k=bounds['k'],a=bounds['a'],b=(1,9)),[
        dict(k=r['k'],a=r['a'],b='1') for r in rows]
