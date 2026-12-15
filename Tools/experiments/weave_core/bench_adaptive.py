"""Paired process-time measurements. Use --sweep for development."""
import csv
import os
import random
from statistics import median
import sys
from bench_algebra import time_plan
from verify_numeric_prover import families
from numeric_prover import optimize


def cases():
    for name,src,_,domains,rows in families():
        p = optimize(src,domains)
        yield name,p,rows
        yield name+' miss',p,[dict(r,a='1') for r in rows]
        if name == 'products':
            cheap = [dict(r,b='10000',c='-10000') for r in rows]
            yield 'cancel',p,cheap
            for period in (2,16,128):
                yield f'every {period}',p,[r if i%period==0 else cheap[i]
                                           for i,r in enumerate(rows)]
            yield 'phases',p,rows[:256]+cheap[256:]
            rng = random.Random(1151)
            yield "random",p,[r if rng.random()<0.1 else cheap[i]
                              for i,r in enumerate(rows)]


def main():
    sweep = '--sweep' in sys.argv
    policies = [-1,0,1,3,7,15,63] if sweep else [-1,-3,0,3,"auto"]
    labels = ['original','guard']+[str(n) for n in policies]
    cpus = sorted(os.sched_getaffinity(0))[:1 if sweep else 4]
    rng = random.Random(2317)
    print('case,'+','.join(labels)+',speedup,min_cpu,max_cpu',flush=True)
    with open('adaptive-pairs.csv','w') as file:
        out = csv.writer(file,lineterminator='\n')
        out.writerow(['case','cpu','trial',*labels])
        for name,p,rows in cases():
            plans = [p.original,p.bind(),*(p.bind(burst=n) for n in policies)]
            ref = list(map(p.original.reference,rows))
            assert all(list(map(f,rows))==ref for f in plans)
            times,ratios = [],[]
            for cpu in cpus:
                os.sched_setaffinity(0,{cpu})
                for f in plans:
                    time_plan(f,rows)
                order = list(range(len(plans)))
                rng.shuffle(order)
                block = []
                for trial in range(len(plans)):
                    ns = [0]*len(plans)
                    for i in order:
                        ns[i] = time_plan(plans[i],rows)
                    order = order[1:]+order[:1]
                    times.append(ns)
                    block.append(ns[0]/ns[-1])
                    out.writerow([name,cpu,trial,*ns])
                ratios.append(median(block))
            print(name,*[round(median(x)) for x in zip(*times)],
                  *[round(fn(ratios),3) for fn in (median,min,max)],sep=',',flush=True)


if __name__=='__main__':
    main()
