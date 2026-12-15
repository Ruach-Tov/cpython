"""Measure complete batches with independent compilation for every strategy."""
import csv
import os
from statistics import median
import sys
from time import thread_time_ns
import tier_plan as t
from egraph_cases import fixtures
from cost_plan import batch as previous


def cases(held):
    if held:
        from tier_holdouts import held as streams
        for name,s,d,rows,_ in streams():
            yield name,s,d,rows
        return
    for part in (False,True):
        for name,s,d,rows,_ in fixtures(part):
            yield name,s,d,rows
            if name=='cubic':
                for size in (32,8192,262144):
                    yield name,s,d,(rows*512)[:size]
                yield 'miss',s,d,[dict(r,x='101') for r in rows]*16


def fixed(s,d,rows,mode):
    if mode=='search':
        r = t.search(s,d)
        if r.selected:
            fn = r.plan.bind(burst='fused')
        elif r.candidates:
            q = t.prove(s,r.candidates[0],d)
            fn = q.bind(burst='fused')
            if fn is q.original:
                fn = t.direct(q.original)
        else:
            fn = t.direct(r.plan)
    else:
        p = t.graph.compile_numeric(s,policy='exact')
        fn = t.direct(p) if mode=='direct' else t.same(p,d)
    return list(map(fn,rows))


def run(held):
    cpus = sorted(os.sched_getaffinity(0))[:2]
    print('case,n,tier,accepted,spills,direct_us,fused_us,search_us,prior_us,selector_us,vs_direct,vs_prior,best_fixed_over_selector',flush=True)
    with open(('held' if held else 'dev')+'-pairs.csv','w') as f:
        write = csv.writer(f,lineterminator='\n').writerow
        write(['case','n','cpu','trial','direct','fused','search','prior','selector'])
        for name,s,d,rows in cases(held):
            expected = fixed(s,d,rows,'direct')
            notes = []
            plans = [lambda m=m:fixed(s,d,rows,m) for m in ('direct','fused','search')]
            plans.extend([lambda:previous(s,d,rows),lambda:t.batch(s,d,rows,report=notes)])
            samples = []
            for cpu in cpus:
                os.sched_setaffinity(0,{cpu})
                for trial in range(5):
                    ns = [0]*5
                    for i in range(5):
                        k = (trial+i)%5
                        start = thread_time_ns()
                        result = plans[k]()
                        ns[k] = thread_time_ns()-start
                        assert result==expected
                        del result
                    write([name,len(rows),cpu,trial,*ns])
                    samples.append(ns)
            note = notes[-1]
            times = list(map(median,zip(*samples)))
            print(name,len(rows),note.tier,note.accepted,note.promotions,
                  *[round(x/1000) for x in times],
                  *[round(median(row[i]/row[4] for row in samples),3) for i in (0,3)],
                  round(min(times[:3])/times[4],3),sep=',',flush=True)


if __name__=='__main__':
    run('--held' in sys.argv)
