"""Compare original and fused length operations on one warmed Pipeline VM."""
import csv
import gc
import hashlib
from importlib.util import find_spec
from pathlib import Path
import os
from statistics import median
import sys
from time import process_time_ns
import _requests
from link import TAG, install
from analyze import lower
from weave_cache import enable

kernel = """
def query(pairs):
    return [(len(a.rstrip(' '))-1, len(b)-len(b.lstrip(' '))) for a,b in pairs]
"""


def run(cpu):
    os.sched_setaffinity(0,{cpu})
    enable(Path(find_spec('pyfiglet').origin).parent)
    import pyfiglet
    fig = pyfiglet.Figlet(font='standard',width=80)
    cls = pyfiglet.FigletBuilder
    fused = cls.smushAmount
    path = pyfiglet.__file__
    # Recompile the identical source outside the hook for the control. Both
    # methods use the live package globals, classes and font resources.
    from types import FunctionType, CodeType
    base = compile(Path(path).read_bytes(),path,'exec',dont_inherit=True)
    for key in ('FigletBuilder','smushAmount'):
        base, = [c for c in base.co_consts if type(c) is CodeType and c.co_name==key]
    original = FunctionType(base,vars(pyfiglet),argdefs=fused.__defaults__)
    assert not original.__closure__
    def frames():
        return [fig.renderText('Weave '+str(i)).encode() for i in range(16)]
    for _ in range(32):
        fig.renderText('Weave 0')
    seen=[[],[]]
    def capture(k,fn):
        def wrapped(length,s,c):
            assert type(s) is str and c==' ' and length is len
            seen[k].append(s)
            return fn(length,s,c)
        return wrapped
    for k,op in enumerate(('rstrip','lstrip')):
        key='_weave_length_'+op
        vars(pyfiglet)[key]=capture(k,vars(pyfiglet)[key])
    ref=frames()
    import _boundary
    pyfiglet._weave_length_rstrip=_boundary.rstrip
    pyfiglet._weave_length_lstrip=_boundary.lstrip
    assert len(seen[0])==len(seen[1])==708
    h=hashlib.sha256()
    for x in ref:
        h.update(len(x).to_bytes(8,'big'))
        h.update(x)
    assert h.hexdigest()=='44eb494c41d5fe1f4a5f942f3ad15435b4df204dd04df3ba5da902429e3c2601'
    out=csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case,cpu,round,first,base_ns,fused_ns,base_calls,fused_calls,base_bytes,fused_bytes'.split(','))
    def measure(name,functions,n,count):
        stats=[]
        for k,fn in enumerate(functions):
            cls.smushAmount=(original,fused)[k]
            for _ in range(3):
                fn()
            stats.append(_requests.measure(fn))
        a,b=stats
        assert a[0]==b[0]
        if name=='figlet':
            assert a[0]==ref
        for j in range(16):
            first=(j+cpu)%2
            times=[0,0]
            for k in (first,1-first):
                cls.smushAmount=(original,fused)[k]
                fn=functions[k]
                gc.collect(0)
                t=process_time_ns()
                for _ in range(count):
                    fn()
                times[k]=(process_time_ns()-t)/(count*n)
            out([name,cpu,j,first,*times,a[1]/n,b[1]/n,a[2]/n,b[2]/n])
        sys.stdout.flush()
    measure('figlet',[frames,frames],16,5)
    q=[]
    for code in (compile(kernel,'query','exec'),lower(kernel.encode(),'query',TAG)):
        ns={}
        install(code,ns)
        exec(code,ns)
        q.append(ns['query'])
    for name,data,count in [
            ('replay',list(zip(*seen)),100),
            ('clean',[('abc','abc')]*708,100),
            ('short',[('abc  ','  abc')]*708,100),
            ('long_kept',[('x'*4096+' ',' '+'x'*4096)]*708,30),
            ('long_trim',[('x'+' '*4096,' '*4096+'x')]*708,2)]:
        measure(name,[lambda fn=fn:fn(data) for fn in q],len(data),count)


def report():
    blocks=[]
    for cpu in range(1,6):
        with open(f'cpu-{cpu}.csv') as f:
            blocks.append(list(csv.DictReader(f)))
    out=csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case,ratio,low,high,base_ns,fused_ns,base_calls,fused_calls,base_bytes,fused_bytes'.split(','))
    for name in dict.fromkeys(r['case'] for r in blocks[0]):
        groups=[[r for r in g if r['case']==name] for g in blocks]
        assert all(len(g)==16 for g in groups)
        values=[median(float(r['base_ns'])/float(r['fused_ns']) for r in g) for g in groups]
        out([name,*[round(f(values),4) for f in (median,min,max)],
             *[round(median(float(r[k]) for g in groups for r in g),4) for k in list(groups[0][0])[4:]]])


if __name__=='__main__':
    run(int(sys.argv[1])) if len(sys.argv)>1 else report()
