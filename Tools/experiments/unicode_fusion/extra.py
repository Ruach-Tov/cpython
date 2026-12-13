"""Repeat the first timing window alone and benchmark slice and HTML assembly."""
import csv, gc, html, io, os, random, sys, time, tracemalloc
from bench import cases, PrettyPrinter, variant
from slices import part, finish

rng = random.Random(118)
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(['case','mode','round','ns','peak'])
peaks = {r['mode']:int(r['peak']) for r in csv.DictReader(open('results.csv'))
         if r['case']=='safe_repr'}
name, fn, doc, loops = cases[0]
modes = ['stock','writer','join']
for i in range(7):
    rng.shuffle(modes)
    for mode in modes:
        PrettyPrinter._safe_repr = variant(mode)
        gc.collect()
        start = time.perf_counter_ns()
        fn(doc)
        out.writerow([name, mode, i, time.perf_counter_ns()-start, peaks[mode]])
        sys.stdout.flush()

def eager(rows):
    cells = [f"<tr><td>{i}</td><td>{html.escape(value)}</td></tr>" for i,value in rows]
    return '<table>'+''.join(cells)+'</table>'

def writer(rows):
    sink = io.StringIO()
    write = sink.write
    write('<table>')
    for i,value in rows:
        write('<tr><td>')
        write(str(i))
        write('</td><td>')
        write(html.escape(value))
        write('</td></tr>')
    write('</table>')
    return sink.getvalue()

def measure(name, a, b, mode, loops):
    assert a() == b()
    functions = [('stock',a),(mode,b)]
    peak = {}
    for key,f in functions:
        gc.collect()
        tracemalloc.start()
        result = f()
        peak[key] = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        del result
    for i in range(9):
        rng.shuffle(functions)
        for key,f in functions:
            start = time.perf_counter_ns()
            for _ in range(loops):
                f()
            out.writerow([name,key,i,(time.perf_counter_ns()-start)//loops,peak[key]])

rows = [(i,'Heath & Quill '+str(i)) for i in range(1000)]
measure('html', lambda:eager(rows), lambda:writer(rows), 'writer', 40)
for length in (80, 1024, 16384):
    words = ['[' + 'a'*length + str(i) + ']' for i in range(1000)]
    measure(f'slice{length}', lambda:''.join(s[1:-1] for s in words),
            lambda:finish(tuple(part(s,1,-1) for s in words)), 'spans', max(1,2000//length))
