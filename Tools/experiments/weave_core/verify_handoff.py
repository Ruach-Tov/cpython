"""Verify the first transfer and subsequent exact results independently."""
from ratio_plan import compile_numeric
from verify_decimal import outcome
import sys


def verify(audit):
    p = compile_numeric('float(a)*float(b)+float(x)/float(y)')
    row = dict(a='12.34',b='100',x='1',y='12')
    # Division at word 5 consumes two factors of 2. Continue at ADD.
    if audit:
        assert p.probe(row) == ('handoff',6,2,3)
    assert p(row) == '14809/12'
    row.update(y='8')
    assert p.probe(row) == ('native',7,1)
    assert p(row) == '1234.125'
    row.update(y='65537')
    assert p.probe(row) == ('promote',5,3)
    assert p(row) == p.reference(row)
    row.update(y='0')
    assert outcome(p,row)[0] is ZeroDivisionError
    q = 'float(x)/float(y)'
    p = compile_numeric(q+'*float(y)+'+q)
    row.update(y='3')
    if audit:
        assert p.probe(row) == ('handoff',3,1,3)
    assert p(row) == '4/3'
    p = compile_numeric(q+'/float(a)')
    row.update(a='65537')
    if not audit:
        assert p.probe(row) == ('promote',4,2)
    assert p(row) == '1/196611'
    p = compile_numeric(q+'+float(z)')
    assert outcome(p,row) == (KeyError,('z',))
    plans = [compile_numeric(q,destination=s) for s in
             ('str','csv','json','rational','float32','float64')]
    count = 0
    for k in range(64):
        for factor in (1,3,5,7,25,65533,65537):
            for n in ('0','-0','-1','2','-9223372036854775808','9223372036854775807'):
                r = dict(x=n,y=str(-factor*(1<<k)))
                for p in plans:
                    assert outcome(p,r) == outcome(p.reference,r), (r,p.destination)
                    count += 1
    print(count,'factor and boundary checks passed')


if __name__ == '__main__':
    verify('--audit' in sys.argv)
