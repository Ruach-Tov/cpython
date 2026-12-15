"""Paired warm calls. Include a same-expression fused control."""
import csv
import os
from dataclasses import replace
from statistics import median
from random import Random
from bench_algebra import time_plan
from egraph_cases import fixtures
from bounded_egraph import search
from numeric_prover import NATIVE, prove


def cases():
    for part in (False,True):
        for name,s,d,rows,_ in fixtures(part):
            report = search(s,d)
            p = prove(s,report.selected or report.candidates[0],d)
            if not p.safe or p.after[-1].status!=NATIVE:
                continue
            yield name,p,rows
            if name=='cubic':
                rng = Random(345)
                yield 'shuffled',p,[dict(rng.sample(list(r.items()),len(r))) for r in rows]
                yield 'domain miss',p,[dict(r,x='101') for r in rows]


def run():
    cpus = sorted(os.sched_getaffinity(0))[:3]
    names = ['original','direct','candidate','guard','two_pass','fused','same']
    print('case,'+','.join(names)+',vs_guard,vs_direct,min_cpu,max_cpu')
    with open('operand-pairs.csv','w') as fp:
        writer = csv.writer(fp,lineterminator='\n')
        writer.writerow(['case','cpu','trial',*names])
        for name,p,rows in cases():
            # Force the previous guard only for safe, proved candidates.
            q = replace(p,selected=True)
            plans = [p.original,q.bind(burst=-1),replace(q,original=q.candidate).bind(burst=-1),
                     q.bind(burst=-3),p.bind(burst='two_pass'),p.bind(burst='fused')]
            if p.before[-1].status==NATIVE:
                plans.append(replace(q,candidate=q.original).bind(burst='fused'))
            expected = list(map(p.original.reference,rows))
            assert all(list(map(fn,rows))==expected for fn in plans)
            times,prior,direct = [],[],[]
            for cpu in cpus:
                os.sched_setaffinity(0,{cpu})
                block = []
                for trial in range(len(plans)):
                    ns = [0]*len(plans)
                    for i in range(len(plans)):
                        k = (i+trial)%len(plans)
                        ns[k] = time_plan(plans[k],rows)
                    block.append(ns)
                    writer.writerow([name,cpu,trial,*ns]+['']*(len(names)-len(ns)))
                prior.append(median(t[3]/t[5] for t in block))
                direct.append(median(t[1]/t[5] for t in block))
                times.extend(block)
            print(name,*[round(median(c)) for c in zip(*times)],
                  *['']*(len(names)-len(plans)),
                  *[round(v,3) for v in (median(prior),median(direct),min(direct),max(direct))],
                  sep=',',flush=True)


if __name__=='__main__':
    run()
