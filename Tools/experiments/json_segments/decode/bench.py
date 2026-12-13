"""Matched GIL Pipeline decoder workers, with one active at a time."""
import csv
import gc
import hashlib
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import process_time_ns as clock

root = Path(__file__).resolve().parent


def cases():
    def array(tokens):
        return '['+','.join(tokens)+']'
    def error(text):
        try:
            json.loads(text)
        except json.JSONDecodeError as e:
            return e.msg,e.pos,e.lineno,e.colno
        raise AssertionError
    def project(text):
        return sum(row['price']*row['quantity'] for row in json.loads(text))
    def forward(text):
        msg = json.loads(text)
        msg['status'] = 'processed'
        return json.dumps(msg)
    def run(name, text, fn=json.loads):
        return name,lambda:fn(text)
    yield run('tiny','{"id":123,"ok":true}')
    for label,num in [('null','null'),('zero','0'),('six','123456'),
                      ('negative','-123456'),('nineteen','9223372036854775807'),
                      ('fallback','123456789012345678901234567890'),
                      ('float','123456.125'),('exponent','1.23e-7')]:
        yield run(label,array([num]*10000))
    mixed = array(str((-1)**i * (i*1103515245 % 1000000007)) for i in range(10000))
    yield run('varied',mixed)
    yield run('bytes',mixed.encode())
    yield run('custom',mixed,lambda t:json.loads(t,parse_int=str))
    yield run('late_error',mixed[:-1]+',-]',error)
    yield run('deep','['*150+'-23'+']'*150)
    for name,keys in [('shared_prefix',[f'attribute_{i:02d}' for i in range(40)]),
                      ('distinct_prefix',[chr(65+i%26)+f'{i:02d}attribute' for i in range(40)])]:
        assert all(len(k)==12 for k in keys) and len(set(keys))==40
        yield run(name,json.dumps([dict.fromkeys(keys)]*128))
    yield run('unique_keys',json.dumps({f'attribute_{i:06d}':None for i in range(5120)}))
    rows = [dict(price=i+200,quantity=i%11,**{f'field_{k:02d}':i*100+k for k in range(38)})
            for i in range(256)]
    records = json.dumps(rows)
    yield run('records40',records)
    yield run('consume2',records,project)
    yield run('unicode',json.dumps([['Café 猫 🐈',i+10000,'line\n"\\'] for i in range(1024)],
                                   ensure_ascii=False))
    tool = json.dumps(dict(status='ready',result=[
        dict(id=100000+i,score=i/32,token_count=300+i,ok=True,
             message='line one\nline two',tags=['search','text'],metadata=None)
        for i in range(256)]))
    yield run('tool',tool)
    yield run('forward',tool,forward)


def worker(variant):
    import _json, _requests
    assert Path(_json.__file__).resolve()==root/variant/'_json.so'
    assert type(json._default_decoder.scan_once) is _json.make_scanner
    for name,fn in cases():
        for _ in range(8):
            fn()
        result,calls,size = _requests.measure(fn)
        digest = hashlib.sha256(repr(result).encode()).hexdigest()
        del result
        def elapsed(n):
            start = clock()
            for _ in range(n):
                fn()
            return clock()-start
        reps = max(1,min(20000,round(2000000*3/median(elapsed(3) for _ in range(3)))))
        print(name,digest,calls,size,flush=True)
        for _ in range(12):
            input()
            gc.collect(0)
            print(round(elapsed(reps)/reps,2),flush=True)
        input()  # Wait for the other worker before preparing the next case.


def run(cpu,sweep):
    os.sched_setaffinity(0,{cpu})
    ps = []
    for label in ['base','fused']:
        env = dict(os.environ,PYTHONPATH=str(root/label)+os.pathsep+os.environ.get('PYTHONPATH',''))
        ps.append(subprocess.Popen([sys.executable,__file__,'worker',label],env=env,
                                   stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True))
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case cpu round first base_ns fused_ns base_calls fused_calls base_bytes fused_bytes'.split())
    for name,_ in cases():
        a,b = [p.stdout.readline().split() for p in ps]
        assert a[:2]==b[:2] and a[0]==name
        for j in range(12):
            first = (cpu+j+sweep)%2
            times = [0,0]
            for k in (first,1-first):
                print('go',file=ps[k].stdin,flush=True)
                times[k] = float(ps[k].stdout.readline())
            out([name,cpu,j,first,*times,a[2],b[2],a[3],b[3]])
        sys.stdout.flush()
        for p in ps:
            print('next',file=p.stdin,flush=True)
    for p in ps:
        assert p.wait()==0


def report():
    groups = {}
    for r in csv.DictReader(sys.stdin):
        groups.setdefault(r['case'],{}).setdefault(r['cpu'],[]).append(r)
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case ratio low high base_ns fused_ns base_calls fused_calls base_bytes fused_bytes'.split())
    for name,cpus in groups.items():
        assert len(cpus)==5 and all(len(g)==12 for g in cpus.values())
        v = [median(float(r['base_ns'])/float(r['fused_ns']) for r in g) for g in cpus.values()]
        row = [median(median(float(r[k]) for r in g) for g in cpus.values())
               for k in list(next(iter(cpus.values()))[0])[4:]]
        out([name,*[round(f(v),4) for f in (median,min,max)],*row])


if __name__=='__main__':
    if len(sys.argv)==1:
        report()
    elif sys.argv[1]=='worker':
        worker(sys.argv[2])
    else:
        run(*map(int,sys.argv[1:]))
