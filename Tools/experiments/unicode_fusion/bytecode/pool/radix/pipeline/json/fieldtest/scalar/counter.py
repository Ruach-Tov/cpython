import csv,sys,ctypes,hashlib
from cases import make
lib=ctypes.CDLL(None)
keys='hits atoms dict_calls bindings constructors'.split()
def snapshot():
    return [ctypes.c_ulong.in_dll(lib,k).value for k in keys]
w=csv.writer(sys.stdout,lineterminator='\n').writerow
w(['case',*keys])
for path in sys.argv[1:]:
    for name,sig in {r['case']:r['hash'] for r in csv.DictReader(open(path))}.items():
        fn=make(name)
        for i in range(6):fn()
        old=snapshot()
        result=fn()
        delta=[x-y for x,y in zip(snapshot(),old)]
        assert hashlib.sha256(repr(result).encode()).hexdigest()==sig
        if name=='jsonpatch':assert delta==[67,66,0,0,0],delta
        w([name,*delta])
