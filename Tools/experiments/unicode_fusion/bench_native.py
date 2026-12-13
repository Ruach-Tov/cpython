"""Measure complete calls. Keep the specialized baseline free of wrapper calls."""
import csv, gc, importlib.util, os, random, sys, time, tracemalloc
from pathlib import Path
from common import compose, eager, text, slices, table, value
from _common import native, page
from _assembly import assemble

spec = importlib.util.spec_from_file_location('_json', Path(sys.argv[1])/'split.so')
v5 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v5)
encoder = v5.make_encoder({},None,v5.encode_basestring,None,': ',', ',False,False,True)
encode_bytes = v5.try_utf8
if hasattr(os, 'sched_getaffinity'):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
rng = random.Random(int(sys.argv[2]))
w = csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['case','mode','round','ns','peak','wall_ns'])

def measure(name, methods, expected):
    labels = list(methods)
    loops,peaks = {},{}
    for label,f in methods.items():
        assert f() == expected, (name,label)
        gc.collect()
        tracemalloc.start()
        result = f()
        peaks[label] = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        del result
        n = 1
        while True:
            start = time.process_time_ns()
            for _ in range(n):
                f()
            elapsed = time.process_time_ns()-start
            if elapsed > 1500000 and n >= 4:
                break
            n *= 2
        loops[label] = max(2,int(n*9000000/elapsed))
    for i in range(11):
        rng.shuffle(labels)
        for label in labels:
            f = methods[label]
            n = loops[label]
            wall = time.perf_counter_ns()
            start = time.process_time_ns()
            for _ in range(n):
                f()
            cpu = time.process_time_ns()-start
            wall = time.perf_counter_ns()-wall
            w.writerow([name,label,i,cpu//n,peaks[label],wall//n])
        sys.stdout.flush()

def compare_page(name, fields, rows, obj):
    def build():
        return text('A:')+slices(fields)+text('\n')+table(rows)+text('\n')+value(obj)
    plan = build()
    for b in (False,True):
        if b:
            special = lambda:b''.join((b'A:',assemble(fields,False,True),b'\n',
                                       assemble(rows,True,True),b'\n',encode_bytes(obj)))
        else:
            special = lambda:''.join(('A:',assemble(fields,False,False),'\n',
                                      assemble(rows,True,False),'\n',encoder(obj,0)[0]))
        methods = {'stock':special, 'reuse':lambda:compose(plan,b),
                   'build':lambda:compose(build(),b),
                   'native':lambda:native(b,b'tsthtj','A:',fields,'\n',rows,'\n',obj),
                   'page':lambda:page(b,fields,rows,obj)}
        measure(name+('_bytes' if b else '_str'),methods,eager(plan,b))

rows = [(i,'Heath & Quill '+str(i)) for i in range(1000)]
words = ['['+'a'*1024+']' for _ in range(999)] + ['[🐈]']
records = [{'id':i,'label':'a"&猫'+str(i),'data':[i*.125,False,None]} for i in range(1000)]
tiny = {'x':1}
compare_page('small_page',['[ok]'],rows[:1],tiny)
compare_page('empty',[],[],{})
compare_page('small_wide',['[🐈]'],[(1,'猫 & "x"')],{'name':'é'})
compare_page('page',words,rows,records)
compare_page('large_page',words*4,rows*8,records*4)
for name, code, obj in [('tiny',b'j',tiny),('row',b'h',rows[:1]),('slices',b's',['[ok]']*1000),
                        ('records',b'j',records),('table',b'h',rows)]:
    for b in (False,True):
        if code == b'j':
            special = (lambda:encode_bytes(obj)) if b else (lambda:encoder(obj,0)[0])
            make = value
        else:
            is_table = code == b'h'
            special = lambda:assemble(obj,is_table,b)
            make = table if is_table else slices
        measure(name+('_bytes' if b else '_str'),
                {'stock':special, 'native':lambda:native(b,code,obj),
                 'build':lambda:compose(make(obj),b)}, eager(make(obj),b))
