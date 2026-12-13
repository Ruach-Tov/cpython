"""Paired timings include constructing each plan from scratch."""
import csv
import gc
import os
from statistics import median
import sys
from time import process_time_ns as clock

import _requests
from _properties import defer, eager, excludes, policy, translator
from rich.control import strip_control_codes

queries = tuple(map(policy, ["&<>\"'", "\a\b\v\f\r", "\x1b\n", ',\r\n"', '\\\n"', '\t', '%', '=']))
translate = translator(queries[1], strip_control_codes.__defaults__[0])


def cases():
    numbers = tuple(range(100000,100032))
    for name, fields in [
        ('one', (123456,)), ('row', (17,'Café 🐈',2.125)),
        ('numbers', numbers), ('floats', tuple(i/17 for i in numbers)),
        ('short', ('abc','xyz')), ('long', ('a'*4096,'b')),
        ('dirty', ('<&\r\n', *numbers)), ('uncertain', (1.25,))]:
        for mode in ['query','output','rich']:
            for count in ([1] if mode=='rich' or name=='uncertain' else [1,2,4,8]):
                if name=='uncertain' and mode=='rich':
                    continue
                tests = (policy('e'),) if name=='uncertain' else queries[:count]
                yield name, fields, mode, tests


def build(fields, mode, tests, carry):
    # Unroll independent call sites so Python loop overhead doesn't grow
    # with the number of consumers. A failed proof must still answer exactly.
    ns = dict(make=defer if carry else eager, fields=fields, translate=translate)
    expr = []
    for i,p in enumerate(tests):
        ns['p'+str(i)] = p
        expr.append(f'(p{i}(v) or p{i}(str(v)))' if carry else f'p{i}(v)')
    if mode=='output':
        expr.append('str(v)' if carry else 'v')
    if mode=='rich':
        expr = ['translate(v)']
    exec("def run():\n    v = make(' ', fields)\n    return "+','.join(expr), ns)
    return ns['run']


def previous(fields, mode, tests):
    # Previous prover can skip realization as well. Only compare positive
    # proofs so no extra fallback or caching mechanism is needed here.
    ns = dict(eager=eager, fields=fields, excludes=excludes)
    expr = []
    for i,p in enumerate(tests):
        assert excludes(p,' ',fields,())
        ns['p'+str(i)] = p
        expr.append(f"excludes(p{i}, ' ', fields, ())")
    if mode=='output':
        expr.append("eager(' ',fields)")
    exec("def run():\n    return "+','.join(expr),ns)
    return ns['run']


def run(cpu, comparison):
    os.sched_setaffinity(0,{cpu})
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case mode consumers cpu round first base_ns carry_ns base_calls carry_calls base_bytes carry_bytes'.split())
    for name,fields,mode,tests in cases():
        if comparison == "previous":
            if mode == "rich" or name in ("dirty","uncertain"):
                continue
            a = previous(fields,mode,tests)
        else:
            a = build(fields,mode,tests,False)
        b = build(fields,mode,tests,True)
        ref = ' '.join(map(str,fields))
        assert str(defer(' ',fields)) == eager(' ',fields) == ref
        if mode=='rich':
            assert b() == strip_control_codes(ref)
        for _ in range(30):
            assert a()==b()
        def alloc(f):
            def batch():
                for _ in range(100):
                    f()
            return _requests.measure(batch)[1:]
        x,y = alloc(a),alloc(b)
        def elapsed(f,n):
            t = clock()
            for _ in range(n):
                f()
            return clock()-t
        n = max(20,min(30000,int(2000000*200/max(elapsed(a,200),elapsed(b,200)))))
        for j in range(10):
            first = (cpu+j)%2
            times = [0,0]
            for k in (first,1-first):
                gc.collect(0)
                times[k] = round(elapsed((a,b)[k],n)/n,2)
            out([name,mode,len(tests),cpu,j,first,*times,x[0]/100,y[0]/100,x[1]/100,y[1]/100])
        sys.stdout.flush()


def report():
    groups = {}
    for r in csv.DictReader(sys.stdin):
        key = r['case'],r['mode'],r['consumers']
        groups.setdefault(key,{}).setdefault(r['cpu'],[]).append(r)
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case mode consumers ratio low high base_calls carry_calls base_bytes carry_bytes'.split())
    for key,cpus in groups.items():
        assert len(cpus)==5 and all(len(g)==10 for g in cpus.values())
        v = [median(float(r['base_ns'])/float(r['carry_ns']) for r in g) for g in cpus.values()]
        out([*key,*[round(f(v),3) for f in (median,min,max)],
             *[median(float(g[0][k]) for g in cpus.values()) for k in
               ('base_calls','carry_calls','base_bytes','carry_bytes')]])


if __name__=='__main__':
    run(int(sys.argv[1]),sys.argv[2]) if len(sys.argv)>1 else report()
