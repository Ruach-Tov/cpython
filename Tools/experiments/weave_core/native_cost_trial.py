"""Compare native plans with identical dispatch and the cost of a full guard."""
from itertools import permutations
import os
from statistics import median
from dataclasses import replace
from bench_algebra import time_plan
from bounded_egraph import search
from numeric_prover import prove, NATIVE
from egraph_cases import fixtures


def run():
    print('kernel,original_ns,direct_ns,candidate_ns,guarded_ns')
    for name,src,d,rows,_ in fixtures(False):
        r = search(src,d)
        p = prove(src,r.candidates[0],d)
        if not p.safe or p.before[-1].status!=NATIVE or p.after[-1].status!=NATIVE:
            continue
        # Benchmark-only override of profitability after proof.
        f = replace(p,selected=True)
        plans = [p.original,f.bind(burst=-1),
                 replace(f,original=f.candidate).bind(burst=-1),f.bind(burst=-3)]
        assert all(list(map(fn,rows))==list(map(p.original,rows)) for fn in plans)
        samples = []
        for order in permutations(range(4)):
            ns = [0]*4
            for i in order:
                ns[i] = time_plan(plans[i],rows)
            samples.append(ns)
        print(name,*[round(median(x)) for x in zip(*samples)],sep=',')


if __name__=='__main__':
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    run()
