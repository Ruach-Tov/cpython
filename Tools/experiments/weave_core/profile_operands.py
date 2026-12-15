"""Linux x86-64 SIGPROF samples. Run in an isolated single-thread process."""
from collections import Counter,defaultdict
import ctypes
import os
import subprocess
import sys
from time import process_time
from dataclasses import replace
from egraph_cases import fixtures
from bounded_egraph import search
from numeric_prover import prove


def profile(fn,rows):
    lib = ctypes.CDLL('./operand_sample.so')
    buf = (ctypes.c_ulong*100000)()
    for r in rows:
        fn(r)
    assert lib.begin()==0
    end = process_time()+4
    while process_time()<end:
        for row in rows:
            fn(row)
    n = lib.stop(buf)
    assert n>0
    by_image = defaultdict(Counter)
    addresses = Counter(buf[:n])
    with open('/proc/self/maps') as maps:
        for line in maps:
            span,mode,offset,*rest = line.split()
            if 'x' not in mode:
                continue
            lo,hi = (int(v,16) for v in span.split('-'))
            for pc,hits in addresses.items():
                if lo<=pc<hi:
                    by_image[rest[-1]][pc-lo+int(offset,16)] += hits
    result = Counter()
    for path,counts in by_image.items():
        image = os.path.basename(path)
        if image not in ('python','_numeric_adaptive.so'):
            result[image,'other'] += sum(counts.values())
            continue
        names = subprocess.check_output(['addr2line','-f','-e',path,*map(hex,counts)],
                                        text=True).splitlines()[::2]
        for name,hits in zip(names,counts.values(),strict=True):
            result[image,name] += hits
    return result


if __name__=='__main__':
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    name,s,d,rows,_ = next(fixtures(False))
    choice = replace(prove(s,search(s,d).candidates[0],d),selected=True)
    print('path,image,function,samples',flush=True)
    for mode in sys.argv[1:]:
        fn = (replace(choice,original=choice.candidate).bind(burst=-1)
              if mode=='direct' else choice.bind(burst=-3 if mode=='guard' else 'fused'))
        for (image,sym),hits in profile(fn,rows).most_common():
            print(mode,image,sym,hits,sep=',',flush=True)
