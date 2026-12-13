"""Three matched classifiers, all giving the same four-bit answer and text."""
import csv
import gc
import os
import random
from statistics import median
import sys
from time import process_time_ns as clock

import _properties as p
from pack_cases import reference, rules


def cases(n):
    clean = 'a'*n
    yield 'clean', clean
    yield 'quote_only', '"'+clean[1:]
    yield 'last_in_first_block', '"\x1b'+clean[2:]
    yield 'last_in_second_block', '"'+clean[1:64]+'\x1b'+clean[65:]
    yield 'last_halfway', '"'+clean[1:n//2]+'\x1b'+clean[n//2+1:]
    yield 'last_at_end', '"'+clean[1:-1]+'\x1b'
    yield 'quote_quarter', clean[:n//4]+'"'+clean[n//4+1:]
    yield 'partial', '&'+clean[1:]
    yield 'staged', '&'+clean[1:64]+'\\'+clean[65:128]+','+clean[129:]
    yield 'prefix', '"'


def run(cpu, sweep, scan=False):
    os.sched_setaffinity(0,{cpu})
    rng = random.Random(cpu+100*sweep)
    fs = [p.pack(tuple(map(p.policy,rules[:4])),mode) for mode in ('auto','probe','retire')]
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('length case cpu round hits auto probe retire'.split())
    for n in (4096,65536):
        for name,text in cases(n):
            fields = (text,'a'*n if name=='prefix' else 'b')
            if scan:
                if name=='prefix':
                    continue
                fields = (text,)
            expected = reference(' ',fields,rules[:4])
            def elapsed(fn,reps):
                start = clock()
                for _ in range(reps):
                    fn(' ',fields)
                return clock()-start
            reps = []
            for fn in fs:
                assert fn(' ',fields)==expected
                reps.append(max(8,int(2000000*100/median(elapsed(fn,100) for _ in range(5)))))
            order = [0,1,2]
            for j in range(12):
                rng.shuffle(order)
                times = [0]*3
                for k in order:
                    gc.collect(0)
                    times[k] = round(elapsed(fs[k],reps[k])/reps[k],2)
                out([n,name,cpu,j,expected[0],*times])
            sys.stdout.flush()


def report():
    data = {}
    for r in csv.DictReader(sys.stdin):
        data.setdefault((r['length'],r['case']),{}).setdefault(r['cpu'],[]).append(r)
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('length case probe min_p max_p retire min_r max_r'.split())
    for key,cpus in data.items():
        assert len(cpus)==5 and all(len(g)==12 for g in cpus.values())
        row = []
        for mode in ('probe','retire'):
            ratios = [median(float(r['auto'])/float(r[mode]) for r in g) for g in cpus.values()]
            row.extend(round(f(ratios),3) for f in (median,min,max))
        out([*key,*row])


if __name__=='__main__':
    run(*map(int,sys.argv[1:])) if len(sys.argv)>1 else report()
