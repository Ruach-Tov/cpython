"""Offline search cost and rotating paired row times. No compilation in row times."""
import csv
from itertools import permutations
import os
from statistics import median
import sys
from time import process_time_ns

from bench_algebra import time_plan
from bounded_egraph import search
from egraph_cases import fixtures
from numeric_prover import Choice, optimize


def bind(p):
    return p.bind(burst='auto') if isinstance(p,Choice) else p


def main(held):
    cpus = sorted(os.sched_getaffinity(0))[:4]
    prefix = 'held' if held else 'dev'
    print('case,stop,rounds,nodes,classes,old_selected,new_selected,search_us,original_ns,old_ns,new_ns,vs_original,min_cpu,max_cpu,vs_old,first_candidate,selected')
    with open(prefix+'-egraph-pairs.csv','w') as fp:
        out = csv.writer(fp,lineterminator='\n')
        out.writerow(['case','cpu','trial','original','old','new'])
        for name,source,d,rows,_ in fixtures(held):
            old = optimize(source,d)
            r = search(source,d)
            orig = r.plan.original if r.selected else r.plan
            plans = orig,bind(old),bind(r.plan)
            results = list(map(orig.reference,rows))
            assert all(list(map(p,rows))==results for p in plans)
            costs = []
            for _ in range(9):
                start = process_time_ns()
                search(source,d)
                costs.append((process_time_ns()-start)/1000)
            samples,vs,prior = [],[],[]
            for cpu in cpus:
                os.sched_setaffinity(0,{cpu})
                for p in plans:
                    time_plan(p,rows)
                block = []
                for trial,order in enumerate(permutations(range(3))):
                    ns = [0]*3
                    for i in order:
                        ns[i] = time_plan(plans[i],rows)
                    out.writerow([name,cpu,trial,*ns])
                    samples.append(ns)
                    block.append(ns)
                vs.append(median(a/c for a,b,c in block))
                prior.append(median(b/c for a,b,c in block))
            print(name,r.reason,r.rounds,r.nodes,r.classes,isinstance(old,Choice),
                  bool(r.selected),round(median(costs)),*[round(median(x)) for x in zip(*samples)],
                  *[round(x,3) for x in (median(vs),min(vs),max(vs),median(prior))],
                  r.candidates[0] if r.candidates else '',r.selected,sep=',',flush=True)
            os.sched_setaffinity(0,cpus)


if __name__=='__main__':
    main('--held' in sys.argv)
