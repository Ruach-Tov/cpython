"""Compare state-based dispatch with existing packed policy loops."""
import csv
import gc
import os
import random
from statistics import median
import sys
from time import process_time_ns as clock

import _properties as p
from pack_cases import reference, rules

modes = ('auto', 'probe', 'retire', 'dispatch')
digits = '0123456789'


def cases(n):
    clean = 'a'*n
    yield 'clean4', rules[:4], clean
    yield 'quote', rules[:4], '"'+clean[1:]
    yield 'second', rules[:4], '"'+clean[1:64]+'\x1b'+clean[65:]
    yield 'quarter', rules[:4], clean[:n//4]+'"'+clean[n//4+1:]
    yield 'clean8', rules, clean
    # First six bits satisfied, leaving equals and colon.
    prefix = '"\x1b\t%'
    yield 'pair', rules, prefix+clean[len(prefix):]
    yield 'pair_then_byte', rules, prefix+clean[len(prefix):256]+'='+clean[257:]
    yield 'pair_done', rules, prefix+clean[len(prefix):128]+'=:'+clean[130:]
    yield 'staged', rules, prefix+clean[len(prefix):256]+'='+clean[257:n//2]+':'+clean[n//2+1:]
    yield 'range', (*rules[:4],digits), '"\x1b'+clean[2:]
    yield 'range_hit', (*rules[:4],digits), '"\x1b'+clean[2:128]+'7'+clean[129:]
    yield 'overlap', ('xy','yz','xz'), 'xy'+clean[2:]


def run(cpu,sweep):
    os.sched_setaffinity(0,{cpu})
    rng = random.Random(cpu+71*sweep)
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out(['length','case','kind','cpu','round',*modes])
    def measure(name,n,kind,fs,args):
        def elapsed(fn,k):
            x,y = args
            t = clock()
            for _ in range(k):
                fn(x,y)
            return clock()-t
        reps = [max(6,int(1200000*80/median(elapsed(fn,80) for _ in range(3)))) for fn in fs]
        order = list(range(len(fs)))
        for j in range(10):
            rng.shuffle(order)
            times = [0]*len(fs)
            for k in order:
                gc.collect(0)
                times[k] = round(elapsed(fs[k],reps[k])/reps[k],2)
            out([n,name,kind,cpu,j,*times])
        sys.stdout.flush()
    for size in (4,8):
        policies = tuple(map(p.policy,rules[:size]))
        def factory(mode):
            return lambda x,y:p.pack(x,mode)
        measure('compile',size,'setup',[factory(m) for m in modes],(policies,None))
    for n in (4096,65536):
        for name,sets,text in cases(n):
            policies = tuple(map(p.policy,sets))
            fs = [p.pack(policies,mode) for mode in modes]
            for kind,fields in [('scan',(text,)),('copy',(text,'b'))]:
                expected = reference(' ',fields,sets)
                for fn in fs:
                    assert fn(' ',fields)==expected
                measure(name,n,kind,fs,(' ',fields))


def report():
    data = {}
    for r in csv.DictReader(sys.stdin):
        data.setdefault((r['length'],r['case'],r['kind']),{}).setdefault(r['cpu'],[]).append(r)
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out(['length','case','kind',*[m+'_ns' for m in modes],
         *[m+suffix for m in modes[:-1] for suffix in ('_ratio','_min','_max')]])
    for key,cpus in data.items():
        assert len(cpus)==5 and all(len(g)==10 for g in cpus.values())
        row = [median(median(float(r[m]) for r in g) for g in cpus.values()) for m in modes]
        for mode in modes[:-1]:
            ratios = [median(float(r[mode])/float(r['dispatch']) for r in g) for g in cpus.values()]
            row.extend(f(ratios) for f in (median,min,max))
        out([*key,*[round(x,3) for x in row]])


if __name__=='__main__':
    run(*map(int,sys.argv[1:])) if len(sys.argv)>1 else report()
