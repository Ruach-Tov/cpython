import csv, ctypes, importlib.util, json, sys
from pathlib import Path
from statistics import median
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['method','case','samples','timer','prepare','classify','record'])
for mode in ('keep','compact'):
    so=next(Path('tile_'+mode).glob('_common*.so')).resolve()
    spec=importlib.util.spec_from_file_location('_common',so)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    lib=ctypes.CDLL(str(so))
    count=ctypes.c_uint.in_dll(lib,'samples_taken')
    stamps=((ctypes.c_uint64*5)*8192).in_dll(lib,'stamps')
    for case,tail in [('clean','a'),('end','\n'),('middle','\n'+'a'*7),('two','\n'+'a'*7+'\n')]:
        x=['['+'a'*n+tail+']' for n in [16-len(tail)]*63936]
        ref=json.encoder.encode_basestring(''.join(s[1:-1] for s in x)).encode()
        assert mod.native(True,b'qse',x)==ref
        count.value=0
        for _ in range(100):
            mod.native(True,b'qse',x)
        rows=stamps[:count.value]
        out.writerow([mode,case,len(rows)]+[median(r[i+1]-r[i] for r in rows) for i in range(4)])
