"""Separate first-touch sensitivity check on the plain-ASCII control."""
import os,resource,time,sys,importlib.util
from pathlib import Path
from _common import native
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
path=next(Path('pre_class').glob('_common*.so'))
spec=importlib.util.spec_from_file_location('_common',path.resolve())
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
words=['['+'a'*n+']' for n in [1024]*999]
plain=''.join(s[1:-1] for s in words)
for b in [False,True]:
    expected=('"'+plain+'"')
    if b:expected=expected.encode()
    for name,fn in [('before',lambda:old.native(b,b'qse',words)),
                    ('after',lambda:native(b,b'qse',words)),
                    ('v5',lambda:old.native(b,b'j',old.native(False,b's',words)))]:
        assert fn()==expected
        def faults():return resource.getrusage(resource.RUSAGE_SELF).ru_minflt
        for _ in range(10):fn()
        count=faults()
        start=time.process_time_ns()
        for _ in range(200):fn()
        print(os.getenv('MALLOC_MMAP_THRESHOLD_','default'),os.getenv('MALLOC_TRIM_THRESHOLD_','default'),b,name,
              round((time.process_time_ns()-start)/200000,1),(faults()-count)/200)
