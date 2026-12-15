"""Development-only differential checks for the bounded search."""
from itertools import product
from random import Random

from bounded_egraph import search
from egraph_cases import fixtures
from numeric_prover import Domain, prove
from verify_numeric_prover import families, F, E, point
from verify_decimal import outcome


def run():
    for name,source,domains,rows,_ in fixtures(False):
        r = search(source,domains)
        assert search(source,domains,skip_native=True).selected==r.selected
        assert r.candidates and r.nodes<=512 and r.rounds<=8
        assert search(source,domains).candidates==r.candidates
        if name=='cubic':
            assert r.candidates[0].count('float(')==7  # Horner
        if name=='determinant':
            assert r.selected
        for text in r.candidates:
            p = prove(source,text,domains)
            for row in rows:
                a,b = p.original(row),p.candidate(row)
                assert int(a.split('.')[0])==int(b.split('.')[0])
                assert not p.safe or a==b
    for _,source,_,d,rows in families():
        r = search(source,d)
        assert r.selected
        for sink in ('str','csv','json','float32','float64','rational'):
            p = search(source,d,destination=sink).plan
            f = p.bind(burst='auto')
            for row in [*rows,{},dict(rows[0],a='1'),dict(rows[0],b='bad')]:
                assert outcome(f,row)==outcome(p.original,row)
    d = {k:Domain(-4,4) for k in 'abc'}
    assert not search(F,d,limit=2).selected
    assert not search(F,{}).selected
    assert not search('float(a)/float(b)',d).selected
    assert not search('+'.join(['float(a)']*17),d).selected
    for values in product(['-4','4','0','-0'],repeat=3):
        fields = {k:point(x) for k,x in zip('abc',values)}
        for text in search(E,fields).candidates:
            choice = prove(E,text,fields)
            row = dict(zip('abc',values))
            assert not choice.safe or choice.original(row)==choice.candidate(row)
    rng = Random(445)
    count = 0
    for _ in range(100):
        terms = [f'float({rng.choice("abc")})' for _ in range(rng.randint(3,10))]
        while len(terms)>1:
            rng.shuffle(terms)
            terms.append(f'({terms.pop()}{rng.choice("+*")}{terms.pop()})')
        source = terms[0]
        for cap in (24,128):
            r = search(source,d,limit=cap)
            assert r.nodes<=cap and r.candidates
            for text in r.candidates:
                prove(source,text,d)
                count += 1
    print(count,'random candidate polynomial checks passed')


if __name__=='__main__':
    run()
