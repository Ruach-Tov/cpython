"""Locate the point where a disappearing costly prefix fools prediction."""
from statistics import median
from time import thread_time_ns
import os
from bench_cost import cases,graph,batch


def run():
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    _,s,d,rows = next(cases(True))
    _,_,_,early = next(x for x in cases(True) if x[0]=='early')
    print('prefix,original_us,dynamic_us,speedup,searches')
    for length in (0,8,16,24,32,40,48,64,96,128,256,512,1024,2048):
        data = rows[:length]+early[-1:]*(2048-length)
        times,notes = [],[]
        for j in range(6):
            ns = [0,0]
            outputs = [None,None]
            for i in (j%2,1-j%2):
                start = thread_time_ns()
                outputs[i] = (batch(s,d,data,report=notes) if i else
                              list(map(graph.compile_numeric(s,policy='exact'),data)))
                ns[i] = thread_time_ns()-start
            assert outputs[0]==outputs[1]
            times.append(ns)
        print(length,*[round(median(x)/1000) for x in zip(*times)],
              round(median(a/b for a,b in times),3),sum(bool(n.search_ns) for n in notes),sep=',')


if __name__=='__main__':
    run()
