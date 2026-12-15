"""Compare each dispatch outcome to the exact evaluator, including exceptional rows."""
from tier_plan import batch, choose, graph, Domain
from egraph_cases import fixtures
from verify_decimal import outcome
from verify_numeric_prover import E,F


def run():
    total = 0
    paths = set()
    for held in (False,True):
        for name,s,d,rows,_ in fixtures(held):
            for sink in ('str','json','csv','rational','float64','float32'):
                p = graph.compile_numeric(s,policy='exact',destination=sink)
                fn,note = choose(s,d,rows,destination=sink)
                paths.add(note.tier)
                for row in rows:
                    assert outcome(fn,row)==outcome(p.reference,row)
                    total += 1
            if name=='cubic':
                assert choose(s,d,rows*512)[1].tier=='rewrite'
                assert choose(s,d,rows[:20])[1].tier=='direct'
                assert choose(s,d,rows)[1].tier=='fused'
                assert choose(s,d,[dict(r,x='101') for r in rows])[1].tier=='direct'
                assert batch(s,{},iter(rows))==batch(s,d,tuple(rows))
            if name not in ('cubic','determinant'):
                continue
            class Trap(dict):
                def get(self,*args):
                    raise AssertionError('called custom mapping')
            p = graph.compile_numeric(s,policy='exact')
            for bad in ({},None,dict(rows[0],a='bad'),dict(rows[0],a='-0'),
                        dict(rows[0],a='1_000'),dict(rows[0],a='1e4097')):
                data = rows.copy()
                data[0] = bad
                data[12] = Trap(rows[12])
                assert outcome(lambda x:batch(s,d,x),data)==outcome(lambda x:list(map(p,x)),data)
    assert paths=={'fused','rewrite'}
    wide = {k:Domain(-4,4) for k in 'abc'}
    rows = [dict(a='-4',b='-4',c='4')]*512
    assert batch(F,wide,rows)==['-0.0']*512
    assert batch(E,wide,rows)==['0.0']*512
    assert batch('float(a)/float(b)',wide,rows)==['1.0']*512
    print(total,'sink comparisons plus tier, fallback and signed-zero checks passed')


if __name__=='__main__':
    run()
