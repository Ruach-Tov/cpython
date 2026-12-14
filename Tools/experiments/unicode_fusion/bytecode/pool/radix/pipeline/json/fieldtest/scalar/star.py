"""Profile the complete response, including headers and UTF-8 conversion."""
import bisect,collections,ctypes,pathlib,subprocess,sys,time
from cases import make
lib=ctypes.CDLL('./sample.so')
fn=make('starlette')
for _ in range(1000):fn()
pcs=(ctypes.c_size_t*100000)()
end=time.process_time()+5
assert lib.begin()==0
while time.process_time()<end:
    for _ in range(100):fn()
n=lib.stop(pcs)
counts=collections.Counter()
for line in pathlib.Path('/proc/self/maps').read_text().splitlines():
    x=line.split()
    if 'r-x' not in x[1]:continue
    lo,hi=[int(i,16) for i in x[0].split('-')]
    offsets=[pc-lo+int(x[2],16) for pc in pcs[:n] if lo<=pc<hi]
    if not offsets:continue
    symbols=[(0,'other')]
    if x[-1].endswith(('python','.so')):
        for row in subprocess.check_output(['nm','-an',x[-1]],text=True).splitlines():
            a=row.split()
            if len(a)==3 and a[1] in ('t','T'):symbols.append((int(a[0],16),a[2]))
    symbols.sort()
    for off in offsets:counts[symbols[bisect.bisect_right(symbols,(off,'~'))-1][1]]+=1
for name,total in counts.most_common():print(sys.argv[1],name,total,n)
