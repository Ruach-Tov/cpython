import ctypes
import json
import official_dumps as b
import reuse

reuse.prepared = reuse.load('./counted.so')
reuse.modules['lazy'] = reuse.prepared
lib = ctypes.CDLL('./counted.so')
names = ['hits','dict_calls','bindings','constructors']
def values():
    return [ctypes.c_ulong.in_dll(lib,n).value for n in names]
reuse.select('lazy')
assert values()==[0,0,0,1]
print('case,calls',*names,sep=',')
for case in [*b.CASES,'unsupported']:
    before=values()
    if case in b.CASES:
        obj,n=getattr(b,case)
        b.bench_json_dumps([(obj,range(n))])
        expected=[n,0,0,0]
    else:
        n=100
        enabled=case=='unsupported'
        json._default_encoder.check_circular=enabled
        for _ in range(n):
            try:
                json.dumps([object()])
            except TypeError:
                pass
            else:
                raise AssertionError
        expected=[n,n if enabled else 0,n,n]
    diff=[x-y for x,y in zip(values(),before)]
    print(case,n,*diff,sep=',')
    assert diff==expected
