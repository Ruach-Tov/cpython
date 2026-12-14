"""Linux x86-64 single-threaded SIGPROF. Symbolize after stopping the timer."""
from bisect import bisect_right
from collections import Counter
import csv
import ctypes
from pathlib import Path
import subprocess
import sys
from time import process_time
import measure
import weave

sampler = ctypes.CDLL('./sample.so')
pcs = (ctypes.c_size_t*100000)()


def symbols():
    for line in Path('/proc/self/maps').read_text().splitlines():
        parts = line.split()
        if len(parts) != 6 or 'x' not in parts[1] or not parts[5].startswith('/'):
            continue
        lo, hi = (int(s,16) for s in parts[0].split('-'))
        path = parts[5]
        offset = lo-int(parts[2],16)
        if Path(path).read_bytes()[16:18] == b'\x02\x00':
            offset = 0
        entries = []
        for row in subprocess.run(['nm','-n',path],capture_output=True,text=True).stdout.splitlines():
            fields = row.split()
            if len(fields)==3 and fields[1] in 'tTiI':
                entries.append((int(fields[0],16)+offset, fields[2]))
        yield lo, hi, Path(path).name.split('.cpython')[0], sorted(entries)


def resolve(addr, maps):
    for lo,hi,lib,entries in maps:
        if lo <= addr < hi:
            j = bisect_right(entries,(addr,chr(0x10ffff)))-1
            return lib, entries[j][1] if j>=0 else '?'
    return '?','?'


out = csv.writer(sys.stdout,lineterminator='\n').writerow
out(['shape','variant','library','symbol','samples'])
for shape,text in measure.inputs(256,40):
    if not shape.startswith('xml'):
        continue
    run = weave.bind(weave.compile_sum(),shape,'price','quantity')
    assert run(text) == measure.baseline(shape,text)
    for label,fn in [('tree',lambda t:measure.baseline(shape,t)),('tag',run)]:
        assert sampler.begin()==0
        end = process_time()+4
        while process_time()<end:
            fn(text)
        n = sampler.stop(pcs)
        assert n > 0
        maps = list(symbols())
        counts = Counter(resolve(pc,maps) for pc in pcs[:n])
        for (lib,sym),num in counts.most_common():
            out([shape,label,lib,sym,num])
        sys.stdout.flush()
