"""Fresh plans per batch. Imports and fixture generation are outside the clock."""
from itertools import permutations
import os
import sys
from statistics import median
from time import process_time_ns

from bench_egraph import bind
from bounded_egraph import search
from egraph_cases import fixtures
import expression_graph as graph
from numeric_prover import optimize


def main():
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    print('case,rows,original_us,prior_us,search_us,vs_original,vs_prior')
    for held in (False,True):
        for name,s,d,rows,_ in fixtures(held):
            functions = (lambda:graph.compile_numeric(s,policy='exact'),
                         lambda:bind(optimize(s,d)),lambda:bind(search(s,d,skip_native="--skip-native" in sys.argv).plan))
            expected = list(map(functions[0]().reference,rows))
            for size in (1,32,128,512):
                data = rows[:size]
                times = []
                for order in permutations(range(3)):
                    ns = [0]*3
                    for i in order:
                        start = process_time_ns()
                        results = list(map(functions[i](),data))
                        ns[i] = process_time_ns()-start
                        assert results==expected[:size]
                    times.append(ns)
                print(name,size,*[round(median(c)/1000,1) for c in zip(*times)],
                      *[round(median(t[i]/t[2] for t in times),3) for i in (0,1)],sep=',')


if __name__=='__main__':
    main()
