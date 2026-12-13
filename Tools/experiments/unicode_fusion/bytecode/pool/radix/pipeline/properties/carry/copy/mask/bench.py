"""Joined output plus a bit per ASCII trigger set, with a common native API."""
import csv
import gc
import os
import random
from statistics import median
import sys
from time import process_time_ns as now

import _properties as p
import _requests

from pack_cases import rules, modes, reference

policies = tuple(map(p.policy, rules))


def cases():
    for n in (16, 256, 2048, 4096, 65536):
        yield str(n), ('a'*n, 'b')
    yield 'mixed', ('AZa09 -_'*512, 'b')
    yield 'partial', ('<&'+'x'*4094, 'y')
    yield 'late', ('x'*4094+'\x1b"', 'z')
    yield 'early', ('"\x1b\t%=:'+'x'*4090, 'z')
    yield 'prefix', ('"\x1b\t%=:','a'*4096)
    yield 'latin1', ('ëÀßÿ'*1024, 'b')
    yield 'wide', ('a'*4096, '🐈')
    yield 'many', ('abcde0123456789',)*256
    yield 'numbers', tuple(range(100000,100032))


def worker(cpu, sweep):
    os.sched_setaffinity(0,{cpu})
    rng = random.Random(cpu + 500*sweep)
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case count cpu method hits calls bytes'.split()+[f'ns{i}' for i in range(10)])
    for case,fields in cases():
        for count in (1,2,4,8):
            expected = reference(' ',fields,rules[:count])
            def elapsed(fn,n):
                start = now()
                for _ in range(n):
                    fn(' ',fields)
                return now()-start
            data = {}
            for mode in modes:
                fn = p.pack(policies[:count],mode)
                for _ in range(12):
                    assert fn(' ',fields)==expected
                def batch():
                    for _ in range(100):
                        fn(' ',fields)
                _,calls,size = _requests.measure(batch)
                n = max(6,min(15000,int(600000*40/max(1,elapsed(fn,40)))))
                data[mode] = fn,n,calls/100,size/100,[]
            order = list(modes)
            for _ in range(10):
                rng.shuffle(order)
                for mode in order:
                    fn,n,_,_,times = data[mode]
                    gc.collect(0)
                    times.append(round(elapsed(fn,n)/n,2))
            for mode,(_,_,calls,size,times) in data.items():
                out([case,count,cpu,mode,expected[0],calls,size,*times])
            sys.stdout.flush()


def report():
    groups = {}
    for row in csv.DictReader(sys.stdin):
        key = row['case'],row['count']
        groups.setdefault(key,{}).setdefault(row['cpu'],{})[row['method']] = [
            float(row[f'ns{i}']) for i in range(10)]
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case count base strategy ratio low high'.split())
    for key,cpus in groups.items():
        assert len(cpus)==5
        for base,strategy in [('repeat','auto'),('alphabet','auto'),('scan','copy'),
                              ('repeat','copy'),('repeat','scan')]:
            ratios = [median(a/b for a,b in zip(g[base],g[strategy])) for g in cpus.values()]
            out([*key,base,strategy,*[round(op(ratios),3) for op in (median,min,max)]])


if __name__=='__main__':
    worker(*map(int,sys.argv[1:])) if len(sys.argv)>1 else report()
