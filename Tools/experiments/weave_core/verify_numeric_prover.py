"""Check universal facts against concrete executions, including negative zero."""
from collections import Counter
from itertools import product
from random import Random
from unittest import TestCase
from numeric_prover import optimize, Choice, Domain, prove, NATIVE, UNKNOWN, SPILL, NZ, PZ
from verify_decimal import outcome

F = '(float(b)+float(c))*float(a)'
E = 'float(a)*float(b)+float(a)*float(c)'


def point(x):
    return Domain(int(x),int(x),negative_zero=x=='-0')


def families():
    k = 5*10**18
    yield 'products', E, F, dict(a=point(10**16+1),b=Domain(9999,10510),
        c=Domain(-10509,-9998)), [dict(a=str(10**16+1),b=str(9999+i),c=str(-9998-i))
                                 for i in range(512)]
    yield 'sum', F, E, dict(a=point(2),b=point(k),c=Domain(k+5,k+5115,10)), [
        dict(a='2',b=str(k),c=str(k+5+10*i)) for i in range(512)]


def check(p,row):
    left,right = p.original,p.candidate
    u,v = left(row),right(row)
    assert p(row)==u
    if p.safe:
        assert u==v,(row,p.explain())
    for fn,ans,path in [(left,u,p.before),(right,v,p.after)]:
        f = path[-1]
        actual = SPILL if fn.probe(row)[0]=='promote' else NATIVE
        assert f.status in (UNKNOWN,actual),(row,actual,p.explain())
        if ans in ('-0.0','0.0'):
            assert (NZ if ans=='-0.0' else PZ) in f.zeros
        n = int(ans.split('.')[0])
        assert f.lo <= n <= f.hi
        assert (n-f.residue)%f.modulus==0 if f.modulus else n==f.residue
    return u!=v


def run():
    raises = TestCase().assertRaises
    counts = Counter()
    for values in product([str(n) for n in range(-4,5)]+['-0'],repeat=3):
        r = dict(zip('abc',values))
        fields = {k:point(x) for k,x in r.items()}
        proof = prove(F,E,fields)
        differs = check(proof,r)
        assert proof.safe == (not differs)
        counts['-0' in values,differs] += 1
    assert counts[False,True]==52
    print('point domains (negative zero supplied, difference)',dict(counts))
    for name,src,alt,fields,rows in families():
        p = prove(src,alt,fields)
        assert p.selected
        auto = optimize(src,fields)
        assert isinstance(auto,Choice) and auto.selected
        assert all(auto(r)==p.original(r) for r in rows)
        for r in rows:
            check(p,r)
        if name=='products':
            assert p.before[-1].status==UNKNOWN
            counter = dict(rows[0],b='10000',c='-10000')
            assert p.original.probe(counter)[0]=='native'
            check(p,counter)
        else:
            assert p.before[-1].status==SPILL
            loose = prove(src,alt,dict(fields,c=Domain(fields['c'].lo,fields['c'].hi)))
            assert loose.after[-1].status==UNKNOWN and not loose.selected
        for sink in ('json','str','float32','float64','csv','rational'):
            choice = prove(src,alt,fields,destination=sink)
            bound = choice.bind()
            for row in rows:
                assert outcome(bound,row)==outcome(choice,row)==outcome(choice.original.reference,row)
        class S(str):
            pass
        for row in [{},dict(a='bad'),dict(a='bad',b='NaN',c='1e9999'),
                    dict(rows[0],a=S('2')),dict(rows[0],a='-0'),
                    dict(rows[0],b='1_000'),dict(rows[0],c='1e4097'),
                    {S('a'):'1','b':'2','c':'3'},dict(rows[0],a='٢'),
                    dict(rows[0],c='0'*4097),dict(rows[0],d='extra')]:
            assert outcome(p.bind(),row)==outcome(p,row)==outcome(p.original,row)
    import _numeric_guard
    import struct
    with raises(ValueError):
        _numeric_guard.make(None,None,('k',),b'')
    with raises(ValueError):
        _numeric_guard.make(None,None,(1,),bytes(25))
    accepts = 0
    for d in (Domain(-(1<<63),(1<<63)-1),Domain(-(1<<63),(1<<63)-1,2**64-1),
              Domain(-20,20,5),Domain(-20,20,5,True),Domain(0,0,1,True)):
        bounds = struct.pack('=qqQ?',d.lo,d.hi,d.step,d.negative_zero)
        match = _numeric_guard.make(lambda r:False,lambda r:True,('k',),bounds)
        for text in ['-0','+0','00','-00','-','+',' 0','٢',None,'','1e1','-0.0',
                     '18446744073709551616','99999999999999999999',
                     *map(str,range(-30,31)),*map(str,range(2**63-4,2**63+4)),
                     *map(str,range(-2**63-4,-2**63+4))]:
            assert match({'k':text})==d.accepts(text)
            accepts += 1
    print(accepts,'native domain comparisons')
    wide = {k:Domain(-4,4) for k in 'abc'}
    assert not prove(F,E,wide).safe
    assert prove(F,E,wide,destination='rational').safe
    with raises(ValueError):
        prove(F,'float(a)*float(b)',wide)
    with raises(ValueError):
        prove(F,'float(a)/float(b)',wide)
    with raises(ValueError):
        prove('+'.join(['float(a)']*17),F,wide)
    with raises(ValueError):
        Domain(0,10,3)
    rng = Random(901)
    stats = Counter()
    for _ in range(800):
        dom = {}
        for k in 'abc':
            base = rng.choice([0,-2,10**16,5*10**18,-10**18,2**62,-2**63,
                               rng.randrange(-9999,9999)])
            step = rng.choice([1,2,5,10,100,10**5])
            dom[k] = Domain(base,base+step*rng.randrange(4),step,bool(rng.randrange(2)))
        p = prove(F,E,dom)
        def samples(d):
            return ['-0' if not v and d.negative_zero else str(v)
                    for v in range(d.lo,d.hi+1,d.step)]
        for values in product(*(samples(d) for d in dom.values())):
            check(p,dict(zip('abc',values)))
            stats[p.before[-1].status]+=1
            stats[p.after[-1].status]+=1
    print('sampled concrete paths',dict(stats))


if __name__=='__main__':
    run()
