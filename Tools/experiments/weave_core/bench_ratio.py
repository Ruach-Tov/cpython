"""Compare two independent extension builds in the same warmed process."""
import csv
import os
from statistics import median
from time import process_time_ns
from bench_decimal import workload
from ratio_plan import old, new

def cases():
    for name, expr, sink, rows, _ in workload():
        if name in ('invoice','binary32','exact division','mixed division','thirds','wide products'):
            yield name, expr, sink, rows
    rows = [dict(x=str(3*i+1), y='3', z='0.01', w='7') for i in range(512)]
    q = 'float(x)/float(y)'
    yield 'thirds text', q, 'str', rows
    yield 'thirds binary32', q, 'float32', rows
    yield 'mixed scales', q+'+float(z)', 'str', rows
    yield 'two ratios', q+'+float(z)/float(w)', 'str', rows
    yield 'cancel to JSON', q+'*float(y)', 'json', rows
    yield 'spill', q+'/float(w)', 'str', [dict(r,w='65537') for r in rows]


def compile_pair(expr, sink):
    return [m.compile_numeric(expr,policy='exact',destination=sink) for m in (old,new)]


def measure(fn, rows):
    start = process_time_ns()
    for _ in range(6):
        for r in rows:
            fn(r)
    return (process_time_ns()-start)/(6*len(rows))


def run():
    cpus = sorted(os.sched_getaffinity(0))[:4]
    print('case,old_promoted,new_promoted,new_boundary,old_ns,new_ns,speedup,min_cpu,max_cpu')
    with open('ratio-pairs.csv','w') as file:
        writer = csv.writer(file,lineterminator='\n')
        writer.writerow(['case','cpu','round','old_ns','new_ns'])
        for name,expr,sink,rows in cases():
            a,b = compile_pair(expr,sink)
            assert list(map(a,rows)) == list(map(b,rows)) == list(map(a.reference,rows))
            modes = [[p.probe(r)[0] for r in rows] for p in (a,b)]
            pairs = []
            ratios = []
            for cpu in cpus:
                os.sched_setaffinity(0,{cpu})
                measure(a,rows)
                measure(b,rows)
                block = []
                for trial in range(8):
                    pair = [measure(f,rows) for f in ((b,a) if trial%2 else (a,b))]
                    if trial%2:
                        pair.reverse()
                    pairs.append(pair)
                    block.append(pair[0]/pair[1])
                    writer.writerow([name,cpu,trial,*pair])
                ratios.append(median(block))
            print(name,*[m.count('promote') for m in modes],modes[1].count('boundary'),
                  *[round(median(t)) for t in zip(*pairs)],
                  *[round(f(ratios),3) for f in (median,min,max)],sep=',',flush=True)


if __name__ == '__main__':
    run()
