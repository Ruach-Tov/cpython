"""Longer matched runs. Measure the cost of compiling the table separately."""
import csv
import gc
import os
import random
from statistics import median
import sys
from time import process_time_ns as now

import _properties as p
from bench import policies, reference, rules


def worker(cpu):
    os.sched_setaffinity(0,{cpu})
    rng = random.Random(995+cpu)
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case count cpu round repeat auto scan alphabet compile'.split())
    for name,fields in [('16',('a'*16,'b')),('4096',('a'*4096,'b')),
                        ('65536',('a'*65536,'b')),('early64k',('"\x1b\t%=:'+'x'*65530,'b')),
                        ('many',('abcde0123456789',)*256)]:
        for count in ([2,4,8] if name in ('4096','65536') else [4]):
            tests = policies[:count]
            args = ' ',fields
            expected = reference(*args,rules[:count])
            tasks = [(p.pack(tests,m),args) for m in ('repeat','auto','scan','alphabet')]
            for fn,a in tasks:
                assert fn(*a)==expected
            tasks.append((p.pack,(tests,'auto')))
            def measure(k,n):
                fn,(x,y) = tasks[k]
                start = now()
                for _ in range(n):
                    fn(x,y)
                return now()-start
            counts = [max(16,int(4000000*150/median(measure(k,150) for _ in range(5))))
                      for k in range(len(tasks))]
            order = list(range(len(tasks)))
            for j in range(12):
                rng.shuffle(order)
                times = [0]*len(tasks)
                for k in order:
                    gc.collect(0)
                    times[k] = round(measure(k,counts[k])/counts[k],2)
                out([name,count,cpu,j,*times])
            sys.stdout.flush()


def summarize():
    data = {}
    for r in csv.DictReader(sys.stdin):
        data.setdefault((r['case'],r['count']),{}).setdefault(r['cpu'],[]).append(r)
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case count repeat_ratio min max scan_ratio alphabet_ratio compile_ns auto_ns repeat_ns'.split())
    for key,cpus in data.items():
        assert len(cpus)==5 and all(len(g)==12 for g in cpus.values())
        def ratios(base):
            return [median(float(r[base])/float(r['auto']) for r in g) for g in cpus.values()]
        v = ratios('repeat')
        values = [median(v),min(v),max(v),median(ratios('scan')),median(ratios('alphabet'))]
        values.extend(median(median(float(r[k]) for r in g) for g in cpus.values())
                      for k in ('compile','auto','repeat'))
        out([*key,*map(lambda x:round(x,3),values)])


if __name__=='__main__':
    worker(int(sys.argv[1])) if len(sys.argv)>1 else summarize()
