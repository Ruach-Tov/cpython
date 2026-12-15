"""Differential checks for prevalidated numeric loads."""
from itertools import count
from random import Random
from unittest import TestCase
import _numeric_adaptive as native
from bounded_egraph import search
from egraph_cases import fixtures
from numeric_prover import prove, NATIVE, Domain, MIN, MAX
from verify_decimal import outcome
from verify_numeric_prover import F,E

SINKS = ('str','json','csv','float32','float64','rational')


def run():
    checks = 0
    rng = Random(671)
    for held in (False,True):
        for name,source,d,rows,_ in fixtures(held):
            r = search(source,d)
            for sink in SINKS:
                p = prove(source,r.selected or r.candidates[0],d,destination=sink)
                for mode in ('two_pass','fused'):
                    fn = p.bind(burst=mode)
                    if not p.safe or p.after[-1].status!=NATIVE:
                        assert fn is p.original
                        continue
                    assert fn is not p.original
                    for row in rows:
                        data = dict(rng.sample(list(row.items()),len(row)))
                        assert outcome(fn,data)==outcome(p.original.reference,data)
                        checks += 1
    # Include all 16 slots, all colliding, and compare equal but nonidentical names.
    names = []
    for i in count():
        k = 'field_'+str(i)
        if hash(k)&63==63:
            names.append(k)
        if len(names)==16:
            break
    s = '+'.join(f'float({k})' for k in names)
    domains = {k:Domain(1,99) for k in names}
    f = prove(s,s,domains).bind(burst='fused')
    assert f({k.encode().decode():str(i+1) for i,k in enumerate(reversed(names))})=='136.0'
    for value in (MIN,MAX,-10**18,10**18,0,'-0'):
        d = Domain(int(value),int(value),negative_zero=value=='-0')
        for sink in SINKS:
            p = prove('float(π)','float(π)',{'π':d},destination=sink)
            fn = p.bind(burst='fused')
            for text in (str(value),'0','-0','-00','0.0','1_000','1e3','-','١',
                         str(MIN-1),str(MAX+1),None,'1e4097','NaN'):
                row = {'π':text}
                assert outcome(fn,row)==outcome(p.original,row)
    class S(str):
        pass
    p = prove(F,E,{k:Domain(-4,4) for k in 'abc'})
    assert not p.safe and p.bind(burst='fused') is p.original
    p = prove('float(a)*float(b)','float(b)*float(a)',
              {'a':Domain(1,4),'b':Domain(1,4)})
    fn = p.bind(burst='fused')
    for row in ([],{},dict(a='bad',b='1e4097'),dict(b='1',a=S('3')),
                {S('a'):'1','b':'1'},dict(a='2',b='3',c='4'),dict(a='2',z='3')):
        assert outcome(fn,row)==outcome(p.original,row)
    raises = TestCase().assertRaises
    for spec in (None,(bytes(64),(),0),(bytes([4,0]),(),0),(bytes(2),(),99)):
        with raises(ValueError):
            native.make(None,None,(),b'',None,spec,-5)
    print(checks,'shuffled result comparisons plus boundary and collision checks passed')


if __name__=='__main__':
    run()
