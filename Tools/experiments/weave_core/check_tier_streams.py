"""Post-freeze checks with isolated oracles and unrepresentative samples."""
from tier_holdouts import held
from tier_plan import batch, choose
from verify_decimal import outcome
import expression_graph as graph


def run():
    total = 0
    for name,s,d,rows,oracle in held():
        expected = [str(oracle(**{k:int(v) for k,v in row.items()}))+'.0' for row in rows]
        assert batch(s,d,rows)==expected
        total += len(rows)
        if name=='residual':
            fn,note = choose(s,d,rows)
            assert note.tier=='rewrite'
            p = graph.compile_numeric(s,policy='exact')
            # Keep every sampled position, change almost every other row.
            samples = {(16*i+((7*i+3)%16))*len(rows)//256 for i in range(16)}
            data = [r if i in samples else dict(r,w='1') for i,r in enumerate(rows)]
            assert batch(s,d,data)==list(map(p,data))
            for r in ({},dict(rows[0],w='bad'),dict(rows[0],y=None),dict(rows[0],x='-0')):
                assert outcome(fn,r)==outcome(p,r)
    print(total,'holdout results checked plus misleading samples and exceptions')


if __name__=='__main__':
    run()
