"""Measure end-to-end dispatch, including all per-row domain guards."""
import csv
from itertools import permutations
import os
import sys
from statistics import median
from time import process_time_ns
from bench_algebra import time_plan
from verify_numeric_prover import families
from numeric_prover import optimize, Choice


def run():
    cpus = sorted(os.sched_getaffinity(0))[:4]
    print('case,baseline_ns,direct_ns,guarded_ns,vs_baseline,min_cpu,max_cpu,setup_us')
    with open('numeric-proof-pairs.csv','w') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(['case','cpu','trial','baseline_ns','direct_ns','guarded_ns'])
        for name,source,_,fields,rows in families():
            plan = optimize(source,fields)
            assert isinstance(plan,Choice)
            setup = []
            bind = (lambda p:p) if "--python" in sys.argv else (lambda p:p.bind())
            bind(plan)
            for _ in range(60):
                t = process_time_ns()
                bind(optimize(source,fields))
                setup.append((process_time_ns()-t)/1000)
            tests = [(name,rows,plan.candidate),
                     (name+' miss',[dict(r,a='1') for r in rows],plan.original)]
            if name=='products':
                tests.append(('products cancel',[dict(r,b='10000',c='-10000')
                                                  for r in rows],plan.candidate))
            for case,data,direct in tests:
                plans = [plan.original,direct,bind(plan)]
                expected = list(map(plan.original.reference,data))
                assert all(list(map(p,data))==expected for p in plans)
                pairs,ratios = [],[]
                for cpu in cpus:
                    os.sched_setaffinity(0,{cpu})
                    for p in plans:
                        time_plan(p,data)
                    block = []
                    for trial,order in enumerate(permutations(range(3))):
                        times = [0]*3
                        for i in order:
                            times[i] = time_plan(plans[i],data)
                        pairs.append(times)
                        block.append(times[0]/times[2])
                        out.writerow([case,cpu,trial,*times])
                    ratios.append(median(block))
                print(case,*[round(median(col)) for col in zip(*pairs)],
                      *[round(fn(ratios),3) for fn in (median,min,max)],
                      round(median(setup),2),sep=',',flush=True)
            os.sched_setaffinity(0,cpus)


if __name__=='__main__':
    run()
