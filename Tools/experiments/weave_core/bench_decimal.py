"""Paired warm timings, using independent previous and current modules."""
import csv
from decimal import Decimal as D
from fractions import Fraction
import os
import random
import statistics
import sys
import time

# Native coverage categories are measured separately, outside timing.
def workload():
    prices = [dict(x=f'{i%300}.{(i*73)%100:02}', y=str(i%21+1),
                   z=f'0.{i%100:02}') for i in range(512)]
    yield 'sum','float(x)+float(z)','str',prices,lambda r:str(D(r['x'])+D(r['z']))
    yield 'invoice','float(x)*float(y)+float(z)','json',prices,lambda r:str(D(r['x'])*D(r['y'])+D(r['z']))
    yield 'exact division','float(x)/float(y)','str',[dict(x=str(i),y=str(2**(i%10+1))) for i in range(512)],lambda r:str(D(r['x'])/D(r['y']))
    yield 'mixed division','float(x)/float(y)','str',prices,None
    yield 'thirds','float(x)/float(y)','rational',[dict(x=str(i*3+1),y='3') for i in range(512)],None
    yield 'binary32','float(x)*float(y)+float(z)','float32',prices,None
    yield 'binary64','float(x)*float(y)+float(z)','float64',prices,lambda r:float(D(r['x'])*D(r['y'])+D(r['z']))
    yield 'cancellation','(float(x)+float(y))-float(x)','str',[dict(x='1e16',y=str(i)) for i in range(512)],lambda r:str((D(r['x'])+D(r['y']))-D(r['x']))
    yield 'wide products','float(x)*float(y)','str',[dict(x=str(10**16+i+1),y='98983') for i in range(512)],lambda r:str(D(r['x'])*D(r['y']))
    yield 'wide inputs','float(x)+float(y)','str',[dict(x=str(10**22+i*10+1),y='0.1') for i in range(512)],lambda r:str(D(r['x'])+D(r['y']))


def scaled_invoice(row):
    # Specialized control for this fixture only: nonnegative, two decimal
    # places for x and z, integer y. Match the exact JSON spelling.
    cents = int(row['x'].replace('.', ''))*int(row['y'])+int(row['z'].replace('.', ''))
    whole, part = divmod(cents,100)
    return f'{whole}.{part:02d}'.rstrip('0') + ('0' if not part else '')


def run():
    import importlib.util
    import _decimal
    assert _decimal.Decimal is D
    import numeric_plan as new
    spec = importlib.util.spec_from_file_location('previous_numeric',os.environ['OLD_NUMERIC'])
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    assert not hasattr(old.Numeric,'probe') and new._weave_decimal
    rng = random.Random(4701)
    cpus = sorted(os.sched_getaffinity(0))[:4]
    print('case,rows,native,boundary,promotion,old_ns,new_ns,ratio,min_cpu,max_cpu,decimal_ns,scaled_ns')
    with open('decimal-pairs.csv','w') as stream:
        writer = csv.writer(stream,lineterminator='\n')
        writer.writerow(('case','cpu','round','old_ns','new_ns','decimal_ns','scaled_ns'))
        for case, expr, dest, rows, dec in workload():
            prev, plan = (m.compile_numeric(expr,policy='exact',destination=dest) for m in (old,new))
            expected = list(map(prev, rows))
            assert list(map(plan,rows)) == expected
            functions = [prev,plan]
            if dec:
                for x,y in zip(map(dec,rows),expected):
                    assert (Fraction(x)==Fraction(y) if isinstance(y,str) else x==y)
                functions.append(dec)
            if case == 'invoice':
                assert list(map(scaled_invoice,rows)) == expected
                functions.append(scaled_invoice)
            modes = [plan.probe(row)[0] for row in rows]
            observations = [[] for fn in functions]
            ratios = []
            for cpu in cpus:
                os.sched_setaffinity(0,{cpu})
                pair = []
                order = list(range(len(functions)))
                for rnd in range(8):
                    if rnd % 2 == 0:
                        rng.shuffle(order)
                    else:
                        order.reverse()
                    times = ['']*4
                    for i in order:
                        fn = functions[i]
                        start = time.process_time_ns()
                        for _ in range(2):
                            for row in rows:
                                fn(row)
                        times[i] = (time.process_time_ns()-start)/(2*len(rows))
                        observations[i].append(times[i])
                    pair.append(times[0]/times[1])
                    writer.writerow((case,cpu,rnd,*times))
                ratios.append(statistics.median(pair))
            ns = [round(statistics.median(v)) for v in observations]
            print(case,len(rows),*(modes.count(k) for k in ('native','boundary','promote')),
                  *ns[:2],*(round(x,3) for x in (statistics.median(ratios),min(ratios),max(ratios))),
                  ns[2] if dec else '', ns[3] if len(ns)>3 else '', sep=',',flush=True)


if __name__ == '__main__':
    run()
