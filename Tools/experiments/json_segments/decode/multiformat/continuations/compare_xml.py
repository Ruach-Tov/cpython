"""Interleave persistent processes using each build's own modules."""
import csv
import os
import random
from statistics import median
import subprocess
import sys
from time import process_time_ns


def worker():
    import bench_decision as b
    for kind, order, pct, doc in b.cases():
        if kind != 'xml':
            continue
        jobs = [b.compile_plan(b.fields, *b.formulas, where=b.conditions,
                               withdraw=flag).xml() for flag in (False, True)]
        expected = b.reference(kind, doc)
        assert all(f.native(doc) == expected for f in jobs)
        print(order, pct, flush=True)
        for line in sys.stdin:
            if line.strip() == 'next':
                break
            cpu, early = map(int, line.split())
            os.sched_setaffinity(0, {cpu})
            f = jobs[early]
            start = process_time_ns()
            a = f(doc)
            v = f(doc)
            elapsed = process_time_ns() - start
            assert a == v == expected
            print(elapsed//2, flush=True)


def run(seed):
    rng = random.Random(seed)
    procs = []
    for path in ('../decision/opt:../decision', 'opt:.'):
        env = dict(os.environ, PYTHONPATH=path+':'+os.environ['PYTHONPATH'])
        procs.append(subprocess.Popen([sys.executable,'-P',__file__,'worker'],
                       env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True))
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out(['order','pct','cpu','round','old_eager','old_early','new_eager','new_early'])
    for _ in range(6):
        labels = [p.stdout.readline().split() for p in procs]
        assert labels[0] and labels[0] == labels[1]
        for cpu in range(1,6):
            for i in range(16):
                times = [0]*4
                for k in rng.sample(range(4),4):
                    p = procs[k//2]
                    print(cpu,k%2,file=p.stdin,flush=True)
                    times[k] = int(p.stdout.readline())
                out([*labels[0],cpu,i,*times])
        for p in procs:
            print('next',file=p.stdin,flush=True)
    for p in procs:
        assert p.wait() == 0


def report():
    groups = {}
    for r in csv.DictReader(sys.stdin):
        groups.setdefault((r['order'],r['pct']),{}).setdefault(r['cpu'],[]).append(r)
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out(['order','pct','reference','candidate','ratio','min','max'])
    for key,group in groups.items():
        assert len(group)==5 and all(len(rows)==16 for rows in group.values())
        for a,b in [('old_eager','old_early'), ('old_early','new_early'),
                    ('new_eager','new_early'), ('old_eager','new_early')]:
            ratios = [median(int(r[a])/int(r[b]) for r in rows) for rows in group.values()]
            out([*key,a,b,*[round(f(ratios),4) for f in (median,min,max)]])


if __name__ == '__main__':
    if len(sys.argv)==1:
        report()
    elif sys.argv[1]=='worker':
        worker()
    else:
        run(int(sys.argv[1]))
