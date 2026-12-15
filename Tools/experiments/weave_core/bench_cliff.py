"""Isolate rewriting from extension layout using identical native code."""
import os
from statistics import median
from bench_algebra import time_plan
from algebra_native import numeric_plan as raw
import algebra


def run():
    expr = 'float(x)/float(y)*float(y)'
    a,b = [m.compile_numeric(expr,policy='exact',destination='json')
           for m in (raw,algebra)]
    assert type(a) is type(b)
    cpus = sorted(os.sched_getaffinity(0))[:4]
    print('divisor,promotions_before,promotions_after,raw_ns,simplified_ns,speedup,min_cpu,max_cpu')
    for y in [3,8,65533,65535,65536,65537,65538,65539,131074]:
        rows = [dict(x=str(i+1),y=str(y)) for i in range(512)]
        assert list(map(a,rows)) == list(map(b,rows)) == list(map(a.reference,rows))
        counts = [sum(p.probe(r)[0]=='promote' for r in rows) for p in (a,b)]
        pairs,ratios = [],[]
        for cpu in cpus:
            os.sched_setaffinity(0,{cpu})
            time_plan(a,rows)
            time_plan(b,rows)
            block = []
            for i in range(6):
                pair = [time_plan(f,rows) for f in ((a,b) if i%2 else (b,a))]
                if not i%2:
                    pair.reverse()
                pairs.append(pair)
                block.append(pair[0]/pair[1])
            ratios.append(median(block))
        print(y,*counts,*[round(median(t)) for t in zip(*pairs)],
              *[round(f(ratios),3) for f in (median,min,max)],sep=',',flush=True)


if __name__ == '__main__':
    run()
