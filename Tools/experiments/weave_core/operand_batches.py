"""Fresh compile, search where requested, bind and return a list."""
from itertools import permutations
from statistics import median
import os
from time import thread_time_ns
from egraph_cases import fixtures
from bounded_egraph import search
from numeric_prover import graph,prove
import _numeric_adaptive as engine


def run():
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    _,s,d,rows,_ = next(fixtures(False))
    def direct():
        p = graph.compile_numeric(s,policy='exact')
        return engine.make(p,None,(),b'',p.native_spec,None,-1)

    def same():
        return prove(s,s,d).bind(burst='fused')

    def horner():
        report = search(s,d)
        return prove(s,report.candidates[0],d).bind(burst='fused')

    print('rows,direct_us,same_us,horner_us,vs_direct,vs_same')
    for size in (512,8192,65536,131072,262144):
        data = rows*(size//512)
        samples = []
        for order in permutations(range(3)):
            ns = [0]*3
            outputs = [None]*3
            for i in order:
                start = thread_time_ns()
                outputs[i] = list(map((direct,same,horner)[i](),data))
                ns[i] = thread_time_ns()-start
            assert outputs[0]==outputs[1]==outputs[2]
            samples.append(ns)
        print(size,*[round(median(x)/1000) for x in zip(*samples)],
              *[round(median(t[i]/t[2] for t in samples),3) for i in (0,1)],sep=',')


if __name__=='__main__':
    run()
