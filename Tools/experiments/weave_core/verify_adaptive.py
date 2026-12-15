"""Compare adaptive and fixed scheduling across phase changes and errors."""
import random
import sys
from unittest import TestCase

import _numeric_adaptive as engine
from numeric_prover import optimize
from verify_decimal import outcome
from verify_numeric_prover import families


def run():
    class Text(str):
        pass

    rng = random.Random(931)
    comparisons = 0
    for name,src,_,domains,rows in families():
        r = rows[0]
        for sink in ('str','json','csv','float32','float64','rational'):
            p = optimize(src,domains,destination=sink)
            plans = [p.bind(burst=n) for n in (-1,0,3,'auto',-3)]
            inputs = [dict(r,a='1'),dict(r,a='-0'),dict(r,b='NaN'),
                      dict(r,a=Text('2')),dict(r,a='1e4097'),dict(r,b='1_000'),
                      dict(r,c=None),dict(r,extra='1'),dict(r,c='-0.00'),
                      {},[],{Text('a'):'1','b':'2','c':'3'},dict(r,c='٢')]
            if name=='products':
                inputs.append(dict(r,b='10000',c='-10000'))
            # Exercise each exceptional input after a run of early guards.
            stream = [x for bad in inputs for x in [*rows[:40],bad]]
            stream.extend(rng.choice(inputs if rng.randrange(2) else rows)
                          for _ in range(512))
            for row in stream:
                expected = outcome(p.original,row)
                for f in plans:
                    assert outcome(f,row)==expected,(name,sink,row,expected,outcome(f,row))
                    comparisons += 1
            assert engine.stats(plans[1])['early']==0
            f = p.bind(burst='auto')
            before = sys.getrefcount(r)
            for _ in range(32):
                f(r)
            assert sys.getrefcount(r)==before
            assert engine.stats(f)==dict(native=0,rescued=5,early=27,missed=0,remaining=25),engine.stats(f)
            f(dict(r,a='1'))
            assert engine.stats(f)['remaining']==0
            assert engine.stats(f)['missed']==1
            f(r)
            assert engine.stats(f)['rescued']==6
            assert engine.stats(f)['remaining']==0
            if name=='products':
                for _ in range(32):
                    f(r)
                cheap = dict(r,b='10000',c='-10000')
                for _ in range(31):
                    f(cheap)
                assert engine.stats(f)['native']>=1
                assert engine.stats(f)['remaining']==0
    with TestCase().assertRaises(TypeError):
        engine.stats(len)
    print(comparisons,'dispatch comparisons passed')


if __name__=='__main__':
    run()
