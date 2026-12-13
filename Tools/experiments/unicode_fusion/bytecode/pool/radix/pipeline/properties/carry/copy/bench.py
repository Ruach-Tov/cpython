"""Required output plus exact answers. Rotate strategy order within each CPU."""
import csv
import gc
import os
import random
import sys
from statistics import median
from time import process_time_ns as clock

import _requests
import _properties as p

reject = ["&<>\"'", "\a\b\v\f\r", "\x1b\n", ',\r\n"', '\\\n"', '\t', '%', '=']
checks = tuple(map(p.policy,reject))


def cases():
    for n in (16,64,256,1024,4096,65536):
        yield str(n), ('a'*n, 'b')
    yield 'row', (17,'Café 🐈',2.125)
    yield 'numbers', tuple(range(100000,100032))
    yield 'many', ('abcde0123456789',)*256
    yield 'mixed', ('AZa09 -_'*512, 'b')
    yield 'early', ('&'+'a'*4095, 'b')
    yield 'late', ('a'*4095+'<', 'b')
    yield 'latin1', ('ÿáé'*1365, 'x')
    yield 'wide', ('a'*4096, '🐈')


def build(name, fields, n, dispatch):
    namespace = dict(fields=fields,scan=p.scan)
    make = dict(direct=p.eager,simd=p.eager,carry=p.defer,
                scalar=p.portable,separate=p.separate,fused=p.fused,single=p.adaptive if dispatch else p.one_policy)
    namespace['make'] = make[name]
    answers = []
    for i in range(n):
        namespace[f'q{i}'] = checks[i]
        if name == 'simd':
            answers.append(f'scan(q{i},v)')
        elif name == 'carry':
            answers.append(f'(q{i}(v) or q{i}(str(v)))')
        else:
            answers.append(f'q{i}(v)')
    answers.append('v' if name in ('direct','simd') else 'str(v)')
    body = "v = make(' ',fields)\n    return " + ','.join(answers)
    if name == 'single':
        body = "return make(' ',fields,q0)"
    exec('def run():\n    '+body,namespace)
    return namespace['run']


def worker(cpu, sweep, dispatch=False, inputs=cases):
    os.sched_setaffinity(0,{cpu})
    rng = random.Random(2026+cpu+10*sweep)
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case queries cpu method calls bytes ns0 ns1 ns2 ns3 ns4 ns5 ns6 ns7 ns8 ns9'.split())
    def elapsed(fn,n):
        start = clock()
        for _ in range(n):
            fn()
        return clock()-start
    for case,fields in inputs():
        text = ' '.join(map(str,fields))
        for count in ([1] if dispatch else [1,2,4,8] if case in ('256','4096','65536','mixed','numbers','many') else [1]):
            expected = (*(set(r).isdisjoint(text) for r in reject[:count]),text)
            methods = ['direct','simd','carry','scalar','separate','fused']
            if dispatch:
                methods = ['direct','simd']
            if count==1:
                methods.append('single')
            data = {}
            for m in methods:
                fn = build(m,fields,count,dispatch)
                for _ in range(12):
                    assert fn()==expected
                def batch():
                    for _ in range(100):
                        fn()
                _,calls,size = _requests.measure(batch)
                n = max(8,min(15000,int(800000*50/max(1,elapsed(fn,50)))))
                data[m] = fn,n,calls/100,size/100,[]
            for _ in range(10):
                rng.shuffle(methods)
                for m in methods:
                    fn,n,_,_,times = data[m]
                    gc.collect(0)
                    times.append(round(elapsed(fn,n)/n,2))
            for m,(_,_,calls,size,times) in data.items():
                out([case,count,cpu,m,calls,size,*times])
            sys.stdout.flush()


def report():
    groups = {}
    for row in csv.DictReader(sys.stdin):
        key = row['case'],row['queries']
        groups.setdefault(key,{}).setdefault(row['cpu'],{})[row['method']] = [
            float(row[f'ns{i}']) for i in range(10)]
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case queries base strategy ratio low high'.split())
    for key,cpus in groups.items():
        assert len(cpus)==5
        pairs = [('direct','fused'),('carry','fused'),('separate','fused'),('simd','fused'),
                 ('direct','scalar'),('simd','single'),('direct','single')]
        for base,strategy in pairs:
            if strategy not in cpus['1']:
                continue
            ratios = [median(a/b for a,b in zip(g[base],g[strategy])) for g in cpus.values()]
            out([*key,base,strategy,*[round(op(ratios),3) for op in (median,min,max)]])


if __name__=='__main__':
    worker(*map(int,sys.argv[1:])) if len(sys.argv)>1 else report()
