"""Paired unmodified timings plus thread CPU phase probes and ablations."""
import csv, ctypes as c, importlib.util, json, os, random, sys
from pathlib import Path
from time import process_time_ns
import _common as original

os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
probe_file = next(Path('ascii_probe').glob('_common*.so')).resolve()
spec = importlib.util.spec_from_file_location('_common',probe_file)
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)
lib = c.CDLL(str(probe_file))
mode = c.c_int.in_dll(lib,'probe_mode')
stages = (c.c_uint64*4).in_dll(lib,'stage_ns')
rng = random.Random(int(sys.argv[1]))
w = csv.writer(sys.stdout,lineterminator='\n')
w.writerow('case output method round ns sizing allocation emission'.split())
names = ['original_scan','reuse','json_twice','json_once','identity']
def case(name,fields,output,all_modes=True):
    inner = ''.join(s[1:-1] for s in fields)
    expected = json.dumps(inner,ensure_ascii=False)
    if output: expected = expected.encode()
    modes = dict(v5=(-1,lambda:original.native(output,b'j',original.native(False,b's',fields))),
                 fused=(-1,lambda:original.native(output,b'qse',fields)),
                 join=(0,lambda:probe.native(False,b's',fields)),
                 quote=(0,lambda:probe.native(output,b'j',inner)))
    for i,method in enumerate(names):
        if all_modes or i in [0,3]:
            modes[method]=(i,lambda:probe.native(output,b'qse',fields))
    labels=list(modes)
    for label,(m,fn) in modes.items():
        mode.value=m
        stages[3]=0
        assert fn()==(inner if label=='join' else expected)
        assert stages[3]==(m>=0)
    for i in range(11):
        rng.shuffle(labels)
        for label in labels:
            m,fn = modes[label]
            mode.value=m
            stages[:] = (0,0,0,0)
            loops=64
            t = process_time_ns()
            for _ in range(loops):
                fn()
            elapsed=process_time_ns()-t
            assert stages[3]==(loops if m>=0 else 0)
            w.writerow([name,'bytes' if output else 'str',label,i,elapsed//loops,
                        *(v//loops for v in stages[:3])] if m>=0 else
                       [name,'bytes' if output else 'str',label,i,elapsed//loops,'','',''])
        sys.stdout.flush()

for i in range(5):
    mode.value=i
    for seq in (['[x]','[a"b]'], ['[\\]','[\n]'], ['[&<\'>]'],['[猫]','[🐈]'],
                ['','x','[]'], ['['+'a'*1024+']']*998+['[\0]']):
        for b in [False,True]:
            text = json.dumps(''.join(s[1:-1] for s in seq),ensure_ascii=False)+'🐈'
            assert probe.native(b,b'qset',seq,'🐈')==(text.encode() if b else text)
shared = ['['+'a'*1024+']' for _ in range(999)]
distinct = ['['+'a'*n+']' for n in [1024]*999]
assert shared==distinct and len(set(map(id,shared)))==1 and len(set(map(id,distinct)))==999
for b in [False,True]:
    case('shared',shared,b)
    case('distinct',distinct,b)
for count in [1,27,333,3996,15984]:
    length=999*1024//count
    assert count*length==999*1024
    case('fields'+str(count),['['+'a'*length+']' for _ in range(count)],True,False)
