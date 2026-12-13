"""Paired measurements. One process, inputs and traced probes outside timing."""
import csv, gc, io, html, os, random, sys, time, tracemalloc
from adaptive import render, reference, pretty
from fusion import PrettyPrinter, _stock, guarded
from slices import part, finish

if hasattr(os, 'sched_getaffinity'):
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
rng = random.Random(1921)
w = csv.writer(sys.stdout, lineterminator='\n')
w.writerow(['case','mode','round','ns','peak','wall_ns'])

def writer(rows):
    sink = io.StringIO()
    write = sink.write
    write('<table>')
    for i, value in rows:
        write('<tr><td>')
        write(str(i))
        write('</td><td>')
        write(html.escape(value))
        write('</td></tr>')
    write('</table>')
    return sink.getvalue()

def measure(name, methods, printer=False):
    labels = list(methods)
    expected = None
    peaks = {}
    loops = {}
    def setup(label):
        if printer:
            PrettyPrinter._safe_repr = methods[label]
            return call
        return methods[label]
    for label in labels:
        fn = setup(label)
        result = fn()
        if label == 'stock':
            expected = result
        assert result == expected
        del result
        gc.collect()
        tracemalloc.start()
        fn()
        peaks[label] = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        n = 1
        while True:
            start = time.process_time_ns()
            for _ in range(n):
                fn()
            elapsed = time.process_time_ns()-start
            if elapsed > 1_000_000:
                break
            n *= 2
        loops[label] = max(1, int(6_000_000*n/elapsed))
    for i in range(11):
        rng.shuffle(labels)
        for label in labels:
            fn = setup(label)
            n = loops[label]
            wall = time.perf_counter_ns()
            start = time.process_time_ns()
            for _ in range(n):
                fn()
            cpu = time.process_time_ns() - start
            wall = time.perf_counter_ns() - wall
            w.writerow([name,label,i,cpu//n,peaks[label],wall//n])
        sys.stdout.flush()

p = PrettyPrinter()
for name, obj in [('tiny',{'x':1}),('empty',{}),('single_unicode',{'🐈':'☀'}),
                  ('nested',[{'id':i, 'values':[0,i]} for i in range(1000)])]:
    def call():
        return p._safe_repr(obj,{},None,0)
    measure(name, {'stock':_stock,'old':guarded,'native':pretty}, True)
PrettyPrinter._safe_repr = _stock
for length in (8,32,80,256,1024,4096,16384):
    words = ['['+'a'*length+str(i)+']' for i in range(1000)]
    measure('slice'+str(length), {'stock':lambda:reference(words),
             'old':lambda:finish(tuple(part(s,1,-1) for s in words)),
             'native':lambda:render(words)})
for name, data, table in [
    ('html', [(i, 'Heath & Quill '+str(i)) for i in range(1000)], True),
    ('one_row', [(1,'x')], True),
    ('html_wide', [(i, '猫 & '+str(i)) for i in range(1000)], True),
    ('html_long', [(i,'x'*2048) for i in range(500)], True),
    ('late_emoji', ['['+'a'*1024+']' for i in range(999)]+['[🐈]'], False),
    ('mixed_dense', ['['+'🐈'*127+'x]' for i in range(1000)], False),
    ('wide', ['['+'🐈'*128+']' for i in range(1000)], False)]:
    methods = {'stock':lambda:reference(data,table),'native':lambda:render(data,table)}
    if table:
        methods['old'] = lambda:writer(data)
    measure(name, methods)
    measure(name+'_utf8', {'stock':lambda:reference(data,table,True),
                            'direct':lambda:render(data,table,True,adaptive=False),
                            'flat':lambda:render(data,table).encode(),
                            'native':lambda:render(data,table,True)})
