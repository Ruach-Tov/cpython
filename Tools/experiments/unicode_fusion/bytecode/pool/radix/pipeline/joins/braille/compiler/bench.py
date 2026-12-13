import csv
import gc
import hashlib
import math
import os
from pathlib import Path
from statistics import median
import sys
from time import process_time_ns
import plotille
import _requests
from adapter import Canvas, Dots, original, specialize
from derive import compile_renderer, emit

series = [[10*math.sin((x+n)/7) for x in range(68)] for n in range(16)]
generated = compile_renderer(Canvas, 'plot', Dots)
assert hasattr(generated, '__weave_plan__')
variants = [original, specialize(), generated]


def frames():
    return [plotille.plot(range(68), points, width=64, height=20).encode()
            for points in series]


def inputs():
    canvases = []
    def capture(c, linesep):
        ref = original(c, linesep)
        assert emit(generated.__weave_plan__, c._canvas, linesep)==ref
        canvases.append((c,linesep))
        return ref
    Canvas.plot = capture
    try:
        data = frames()
    finally:
        Canvas.plot = original
    h = hashlib.sha256()
    for x in data:
        h.update(len(x).to_bytes(8,'big'))
        h.update(x)
    assert h.hexdigest()=='a94296cc7840bc73ab0dd994dbe31ab030e1727a5c102f9ba8333521df119a5e'
    assert len(canvases)==16
    return canvases


def run(cpu):
    os.sched_setaffinity(0,{cpu})
    canvases = inputs()
    def canvas():
        return [c.plot(sep) for c,sep in canvases]
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case,cpu,round,order,base_ns,manual_ns,generated_ns,base_calls,manual_calls,generated_calls,base_bytes,manual_bytes,generated_bytes'.split(','))
    def measure(name,fn,n,repeats):
        stats = []
        for method in variants:
            Canvas.plot = method
            for _ in range(3):
                fn()
            stats.append(_requests.measure(fn))
        assert stats[0][0] == stats[1][0] == stats[2][0]
        for j in range(12):
            order = [(cpu+j+i*(1 if j%6<3 else -1))%3 for i in range(3)]
            times = [0]*3
            for i in order:
                Canvas.plot = variants[i]
                gc.collect(0)
                t = process_time_ns()
                for _ in range(repeats):
                    fn()
                times[i] = (process_time_ns()-t)/(n*repeats)
            out([name,cpu,j,''.join(map(str,order)),*times,
                 *[s[1]/n for s in stats],*[s[2]/n for s in stats]])
        sys.stdout.flush()
        Canvas.plot = original
    measure('plot',frames,16,1)
    measure('canvas',canvas,16,2)
    for name in ['blank','dense','tiny','late_marker','color']:
        c = Canvas(2,2) if name=='tiny' else Canvas(64,20)
        if name=='dense':
            for row in c._canvas:
                for dot in row:
                    dot.fill()
        if name=='late_marker':
            c._canvas[0][-1].marker = 'x'
        if name=='color':
            c._canvas[-1][0].fg = 'red'
        measure(name,lambda:c.plot(),1,2500 if name=='tiny' else 12)


def report():
    blocks=[]
    for cpu in range(1,6):
        with Path(f'cpu-{cpu}.csv').open() as f:
            blocks.append(list(csv.DictReader(f)))
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out(['case','manual','min_manual','max_manual','generated','min_generated','max_generated','generated_vs_manual','min_increment','max_increment',*list(blocks[0][0])[4:]])
    for name in dict.fromkeys(r['case'] for r in blocks[0]):
        groups=[[r for r in block if r['case']==name] for block in blocks]
        ratios=[]
        for a,b in [('base','manual'),('base','generated'),('manual','generated')]:
            assert all(len(g)==12 for g in groups)
            values=[median(float(r[a+'_ns'])/float(r[b+'_ns']) for r in g) for g in groups]
            ratios.extend(round(f(values),4) for f in (median,min,max))
        out([name,*ratios,*[round(median(float(r[k]) for g in groups for r in g),3)
                           for k in list(blocks[0][0])[4:]]])


if __name__=='__main__':
    run(int(sys.argv[1])) if len(sys.argv)>1 else report()
