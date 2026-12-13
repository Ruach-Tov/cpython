"""Sample clean and escaped slices in an isolated Linux process. Run before instrumenting."""
import json, bisect, collections, csv, ctypes as c, os, subprocess, sys, time
from pathlib import Path
import _common
from _common import native
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
binary = _common.__file__
obj = c.CDLL(binary)
symbols = subprocess.check_output(['nm','-nS',binary],text=True)
by_addr = {}
for line in symbols.splitlines():
    fields = line.split()
    if len(fields)==4 and fields[2] in ('t','T'):
        addr,size,_,name = fields
        by_addr[int(addr,16)] = (name,int(size,16))
        if name == 'PyInit__common':
            base = c.cast(obj.PyInit__common,c.c_void_p).value - int(addr,16)
starts = sorted(by_addr)
lib = c.CDLL('./ascii_sample.so')
lib.start_samples.argtypes = [c.c_size_t,c.c_size_t]
copy = c.cast(c.CDLL(None).memcpy,c.c_void_p).value
hits = (c.c_int*(1<<20)).in_dll(lib,'hits')
w = csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['case','symbol','offset','samples'])
def sample(case,run,expected):
    assert run()==expected
    assert lib.start_samples(base,copy)==0
    end = time.process_time()+4
    while time.process_time()<end:
        for _ in range(8):
            run()
    assert lib.stop_samples()==0
    count = c.c_int.in_dll(lib,'samples').value
    totals = collections.Counter()
    for pc,n in enumerate(hits):
        if not n: continue
        i = bisect.bisect_right(starts,pc)-1
        if i < 0: continue
        start = starts[i]
        func,size = by_addr[start]
        if pc>=start+size: continue
        totals[func]+=n
        count-=n
        w.writerow([case,func,hex(pc-start),n])
    copies = c.c_int.in_dll(lib,'copies').value
    w.writerow([case,'memcpy_first_1KiB','',copies])
    w.writerow([case,'unattributed','',count-copies])
    print(case,totals.most_common(4),count,file=sys.stderr)

method=sys.argv[1]
assert Path(binary).parent.name==('pre_class' if method=='stage' else 'batch_'+method)
for name,pos in [('end',15),('middle',8),('clean',None)]:
    x=['['+'a'*n+('\n'+'a'*(15-n) if pos!=None else '')+']'
       for n in [pos if pos!=None else 16]*63936]
    assert len(set(map(id,x)))==len(x)
    expected=json.encoder.encode_basestring(''.join(s[1:-1] for s in x)).encode()
    fn=(lambda:native(True,b'j',native(False,b's',x))) if method=='stage' else (lambda:native(True,b'qse',x))
    sample(name,fn,expected)
