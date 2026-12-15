"""Compare the existing algebra compiler with ordered graph reuse."""
import csv
import os
import sys
from pathlib import Path
from statistics import median
from time import process_time_ns
import algebra
import expression_graph as graph
from math_reference import fixtures,verify
from bench_algebra import time_plan


def compile_time(factory):
    start = process_time_ns()
    for _ in range(80):
        factory()
    return (process_time_ns()-start)/80000


def run(held):
    baseline = {name:h for h,name in (line.split(' ',1) for line in
                Path(__file__).with_name('math-baseline.txt').read_text().splitlines())}
    cpus = sorted(os.sched_getaffinity(0))[:4]
    group = 'holdout' if held else 'development'
    with open('graph-'+group+'-pairs.csv','w') as out:
        writer = csv.writer(out,lineterminator='\n')
        writer.writerow(['case','cpu','round','before_ns','after_ns'])
        print('case,words,nodes,saves,reuses,before_ns,after_ns,ratio,min_cpu,max_cpu,before_compile_us,after_compile_us')
        for case in fixtures(held):
            name,expr,sink,rows,*_ = case
            factories = [lambda m=m:m.compile_numeric(expr,policy='exact',destination=sink)
                         for m in (algebra,graph)]
            a,b = [factory() for factory in factories]
            assert verify(a,case) == verify(b,case) == baseline[name]
            dag = graph.Graph.build(b.code)
            details = graph.explain(b)
            obs,ratios,setup = [],[],[]
            for cpu in cpus:
                os.sched_setaffinity(0,{cpu})
                setup.append([compile_time(f) for f in factories])
                time_plan(a,rows)
                time_plan(b,rows)
                block = []
                for n in range(8):
                    times = [time_plan(f,rows) for f in ((b,a) if n%2 else (a,b))]
                    if n%2:
                        times.reverse()
                    writer.writerow([name,cpu,n,*times])
                    block.append(times[0]/times[1])
                    obs.append(times)
                ratios.append(median(block))
            print(name,len(b.code),len(dag.nodes),details.count(' save '),details.count(' reuse '),
                  *[round(median(col)) for col in zip(*obs)],
                  *[round(fn(ratios),3) for fn in (median,min,max)],
                  *[round(median(col),2) for col in zip(*setup)],sep=',',flush=True)


if __name__=='__main__':
    run('--holdout' in sys.argv)
