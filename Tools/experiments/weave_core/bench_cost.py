"""End-to-end CPU time with a new plan for each timed invocation."""
import csv
import os
from statistics import median
import sys
from time import thread_time_ns

from cost_plan import batch, Domain, engine, graph, search
from egraph_cases import fixtures
from cost_streams import streams


def cases(held):
    if held:
        for name,s,d,rows in streams():
            yield name,s,{k:Domain(*v) for k,v in d.items()},rows
    else:
        for part in (False,True):
            for name,s,d,rows,_ in fixtures(part):
                for n in (32,128,512):
                    yield name,s,d,rows[:n]


def main(held):
    print('case,n,plain_us,direct_us,eager_us,dynamic_us,vs_plain,vs_direct,vs_eager,selected,declined,observed')
    cpus = sorted(os.sched_getaffinity(0))[:2]
    with open(('stream' if held else 'kernel')+'-cost-pairs.csv','w') as fp:
        writer = csv.writer(fp,lineterminator='\n')
        writer.writerow(['case','size','cpu','trial','plain_ns','direct_ns','eager_ns','dynamic_ns',
                         'reason','observed','eligible','misses','forecast_ns','budget_ns','search_ns','probes','vetoes'])
        for name,s,d,rows in cases(held):
            def plain():
                return list(map(graph.compile_numeric(s,policy='exact'),rows))

            def direct():
                p = graph.compile_numeric(s,policy='exact')
                return list(map(engine.make(p,None,(),b'',p.native_spec,None,-1),rows))

            def eager():
                r = search(s,d,skip_native=True)
                return list(map(r.plan.bind(burst='auto') if r.selected else r.plan,rows))

            plans = [plain,direct,eager,lambda:batch(s,d,rows,report=notes,cautious='--initial' not in sys.argv,
                            lookahead=not {'--initial','--cautious'}.intersection(sys.argv))]
            expected = plain()
            times,notes = [],[]
            for cpu in cpus:
                os.sched_setaffinity(0,{cpu})
                for j in range(4):
                    ns = [0]*4
                    for i in range(4):
                        k = (i+j)%4
                        start = thread_time_ns()
                        result = plans[k]()
                        ns[k] = thread_time_ns()-start
                        assert result==expected
                    times.append(ns)
                    writer.writerow([name,len(rows),cpu,j,*ns,*(v for k,v in vars(notes[-1]).items() if k!='selected')])
            print(name,len(rows),*[round(median(x)/1000) for x in zip(*times)],
                  *[round(median(t[i]/t[-1] for t in times),3) for i in range(3)],
                  sum(n.reason=='selected' for n in notes),sum(n.reason=='declined' for n in notes),
                  median(n.observed for n in notes),sep=',',flush=True)


if __name__=='__main__':
    main('--streams' in sys.argv)
