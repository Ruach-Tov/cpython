"""Paired CPU timings against the tagged progressive engine."""
import csv
import os
from statistics import median
from time import process_time_ns
import algebra

X,Y,Z = 'float(x)','float(y)','float(z)'


def cases():
    rows = [dict(x=str(3*i+1),y='3',z='7') for i in range(512)]
    yield 'thirds JSON', f'{X}/{Y}*{Y}', 'json', rows
    yield 'thirds binary32', f'{X}/{Y}*{Y}', 'float32', rows
    yield 'terminating', f'{X}/{Y}*{Y}', 'str', [dict(r,y='8') for r in rows]
    yield 'large prime', f'{X}/{Y}*{Y}', 'str', [dict(r,y='65537') for r in rows]
    yield 'multiply divide', f'{X}*{Y}/{Y}', 'str', rows
    yield 'sum difference', f'{X}+{Y}-{Y}', 'str', rows
    yield 'self ratio', f'{X}/{X}', 'str', rows
    yield 'self difference', f'{X}-{X}', 'str', rows
    yield 'ratio prefix', f'{X}/{Z}/{Y}*{Y}', 'str', rows
    yield 'two cancellations', f'({X}/{Y}*{Y})+{Z}-{Z}', 'str', rows
    yield 'fallback', f'{X}/{Y}*{Y}', 'str', [dict(r,y=' 3 ') for r in rows]
    yield 'invoice control', f'{X}*{Y}+{Z}', 'json', rows


def time_plan(plan,rows):
    start = process_time_ns()
    for _ in range(6):
        for row in rows:
            plan(row)
    return (process_time_ns()-start)/(6*len(rows))


def run():
    cpus = sorted(os.sched_getaffinity(0))[:4]
    print('case,original_ns,simplified_ns,ratio,min_cpu,max_cpu')
    with open('algebra-pairs.csv','w') as out:
        writer = csv.writer(out,lineterminator='\n')
        writer.writerow(['case','cpu','trial','original','simplified'])
        for name,expr,sink,rows in cases():
            a,b = [m.compile_numeric(expr,policy='exact',destination=sink)
                   for m in (algebra.original,algebra)]
            assert list(map(a,rows)) == list(map(b,rows)) == list(map(a.reference,rows))
            pairs,ratios = [],[]
            for cpu in cpus:
                os.sched_setaffinity(0,{cpu})
                time_plan(a,rows)
                time_plan(b,rows)
                block = []
                for trial in range(8):
                    pair = [time_plan(f,rows) for f in ((b,a) if trial%2 else (a,b))]
                    if trial%2:
                        pair.reverse()
                    pairs.append(pair)
                    block.append(pair[0]/pair[1])
                    writer.writerow([name,cpu,trial,*pair])
                ratios.append(median(block))
            print(name,*[round(median(t)) for t in zip(*pairs)],
                  *[round(f(ratios),3) for f in (median,min,max)],sep=',',flush=True)


if __name__ == '__main__':
    run()
