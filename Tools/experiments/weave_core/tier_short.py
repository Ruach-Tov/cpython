"""Isolate short-batch wrapper cost from adjacent expensive search trials."""
from time import thread_time_ns
import os
import tier_plan as t
from bench_tiers import fixed
from tier_holdouts import held


def run():
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    _,s,d,rows,_ = next(held())
    functions = [lambda:fixed(s,d,rows,'direct'),lambda:t.batch(s,d,rows)]
    print('trial,direct_ns,selector_ns')
    for i in range(40):
        ns = [0,0]
        for j in (i%2,1-i%2):
            start = thread_time_ns()
            for _ in range(100):
                functions[j]()
            ns[j] = (thread_time_ns()-start)/100
        print(i,*ns,sep=',')


if __name__=='__main__':
    run()
