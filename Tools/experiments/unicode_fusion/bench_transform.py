"""Compare complete nested transforms with an already fused inner program."""
import csv, gc, html, json, os, random, sys, time, tracemalloc
from _common import native

if hasattr(os, 'sched_getaffinity'):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
rng = random.Random(int(sys.argv[1]))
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
        loops[label] = max(2,int(n*7000000/elapsed))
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

def bench(name, ops, args, transformations):
    def inner():
        return native(False,ops,*args)
    full = transformations[::-1] + ops + b'e'*len(transformations)
    def python_layers():
        s = inner()
        for op in transformations:
            s = json.encoder.encode_basestring(s) if op == ord('q') else html.escape(s)
        return s
    for b in (False, True):
        expected = python_layers()
        if b:
            expected = expected.encode()
        methods = {'stock': (lambda:python_layers().encode()) if b else python_layers,
                   'fused':lambda:native(b,full,*args)}
        if transformations == b'q':
            quote = json.encoder.encode_basestring
            methods['stock'] = ((lambda:quote(native(False,ops,*args)).encode()) if b
                                else (lambda:quote(native(False,ops,*args))))
            methods['v5'] = lambda:native(b,b'j',native(False,ops,*args))
        measure(name+('_bytes' if b else '_str'),methods,expected)

tiny = (['[ok]'], [(1,'Heath & Quill')], {'x':1})
rows = [(i,'Heath & Quill '+str(i)) for i in range(1000)]
records = [{'id':i,'label':'a"&猫'+str(i),'data':[i*.125,False,None]} for i in range(1000)]
ascii_fields = ['['+'a'*1024+']' for _ in range(999)]
emoji = ascii_fields + ['[🐈]']
for name, fields, items, doc in [('tiny',*tiny),('page',emoji,rows,records),
                                 ('large',emoji*4,rows*8,records*4)]:
    bench(name,b'tsthtj',('A:',fields,'\n',items,'\n',doc),b'q')
bench('ascii',b's',(ascii_fields,),b'q')
bench('late_emoji',b's',(emoji,),b'q')
bench('records',b'j',(records,),b'q')
bench('table',b'h',(rows,),b'q')
bench('newlines',b's',(['['+'\n'*1024+']']*256,),b'q')
bench('dense_wide',b's',(['['+'🐈'*128+']']*1000,),b'q')
bench('quote_twice',b's',(emoji,),b'qq')
bench('html_then_json',b'sh',(emoji,rows),b'aq')
bench('json_then_html',b'sh',(emoji,rows),b'qa')
