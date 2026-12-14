import ctypes,os,sys,csv,hashlib
from pathlib import Path
sys.path.insert(0,str(Path('deps').resolve()))
sys.path.insert(0,os.environ['LAZY'])
here=os.getcwd()
os.chdir(os.environ['LAZY'])
import reuse
reuse.prepared=reuse.load('./counted.so')
reuse.modules['lazy']=reuse.prepared
lib=ctypes.CDLL('./counted.so')
reuse.select('lazy')
os.chdir(here)
sys.path.pop(0)
from cases import make
def counters():
    return [ctypes.c_ulong.in_dll(lib,n).value for n in ('hits','dict_calls','constructors')]
write=csv.writer(sys.stdout,lineterminator='\n').writerow
write(['case','guard_pass','fallback','constructors','hash'])
for path in sys.argv[1:]:
    data={r['case']:r['hash'] for r in csv.DictReader(open(path))}
    for name,sig in data.items():
        fn=make(name)
        for _ in range(6):fn()
        start=counters()
        result=fn()
        diff=[x-y for x,y in zip(counters(),start)]
        assert hashlib.sha256(repr(result).encode()).hexdigest()==sig
        write([name,*diff,sig])
