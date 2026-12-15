"""Three engines, same warmed process. Run from the Core directory."""
import csv
from itertools import permutations
import os
from statistics import median

from bench_ratio import cases, measure
from ratio_plan import old, new
from progressive import numeric_plan as adaptive


def fixtures():
    for case in cases():
        if case[0] not in ('binary32','wide products'):
            yield case
    for name,divisors in [('fives',[5**k for k in range(1,10)]),
                          ('mixed terminating',[20,40,125,16,50,250,625,32]),
                          ('gcd cancellation',[3,7,11,13,17,19,23,29])]:
        rows = []
        for i in range(512):
            y = divisors[i%len(divisors)]
            x = (i+1)*y if name == 'gcd cancellation' else i+1
            rows.append(dict(x=str(x),y=str(y)))
        yield name,'float(x)/float(y)','str',rows


def run():
    cpus = sorted(os.sched_getaffinity(0))[:4]
    assert len({m._weave_decimal for m in (old,new,adaptive)}) == 3
    print('case,decimal_ns,ratio_ns,adaptive_ns,vs_decimal,min_cpu,max_cpu,vs_ratio,min_cpu,max_cpu')
    with open('handoff-pairs.csv','w') as out:
        writer = csv.writer(out,lineterminator='\n')
        writer.writerow(['case','cpu','trial','decimal','ratio','adaptive'])
        for name,expr,sink,rows in fixtures():
            plans = [m.compile_numeric(expr,policy='exact',destination=sink)
                     for m in (old,new,adaptive)]
            expected = list(map(plans[0].reference,rows))
            for p in plans:
                assert list(map(p,rows)) == expected
            observations,ratios = [],[]
            for cpu in cpus:
                os.sched_setaffinity(0,{cpu})
                for f in plans:
                    measure(f,rows)
                block = []
                for trial,order in enumerate(permutations(range(3))):
                    t = [0]*3
                    for index in order:
                        t[index] = measure(plans[index],rows)
                    observations.append(t)
                    block.append([t[0]/t[2],t[1]/t[2]])
                    writer.writerow([name,cpu,trial,*t])
                ratios.append(list(map(median,zip(*block))))
            print(name,*[round(median(t)) for t in zip(*observations)],
                  *[round(f(r),3) for r in zip(*ratios) for f in (median,min,max)],
                  sep=',',flush=True)


if __name__ == '__main__':
    run()
