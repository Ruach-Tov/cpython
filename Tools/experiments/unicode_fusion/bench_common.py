"""Paired comparison with v5 and the original producer-specific extension."""
import csv, gc, importlib.util, os, random, sys, time, tracemalloc
from pathlib import Path
from common import compose, eager, text, slices, table, value
from _assembly import assemble

spec = importlib.util.spec_from_file_location('_json', Path(sys.argv[1])/'split.so')
v5 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v5)
encoder = v5.make_encoder({},None,v5.encode_basestring,None,': ',', ',False,False,True)
if hasattr(os,'sched_getaffinity'):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
rng = random.Random(int(sys.argv[2]))
w = csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['case','mode','round','ns','peak','wall_ns'])

def bench(name, plan, special, build=None):
    for binary in (False,True):
        expected = eager(plan,binary)
        methods = {'stock':lambda:special(binary), 'common':lambda:compose(plan,binary)}
        if build:
            methods['build'] = lambda:compose(build(),binary)
        labels = list(methods)
        loops,peaks = {},{}
        for label,f in methods.items():
            assert f() == expected, (name,label,binary)
            gc.collect()
            tracemalloc.start()
            result = f()
            peaks[label] = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            del result
            n = 1
            while True:
                start = time.process_time_ns()
                for _ in range(n):
                    f()
                elapsed = time.process_time_ns()-start
                if elapsed > 1500000 and n >= 8:
                    break
                n *= 2
            loops[label] = max(2,int(n*9500000/elapsed))
        for i in range(11):
            rng.shuffle(labels)
            for label in labels:
                f = methods[label]
                n = sorted(loops.values())[1]
                wall = time.perf_counter_ns()
                start = time.process_time_ns()
                for _ in range(n):
                    f()
                cpu = time.process_time_ns()-start
                wall = time.perf_counter_ns()-wall
                w.writerow([name+('_bytes' if binary else '_str'),label,i,
                            cpu//n,peaks[label],wall//n])
        sys.stdout.flush()

def json_out(obj,b):
    return v5.try_utf8(obj) if b else encoder(obj,0)[0]

tiny = {'x':1}
records = [{'id':i,'label':'a"&猫'+str(i),'data':[i*.125,False,None]} for i in range(1000)]
for name,obj in [('tiny',tiny),('records',records),('numbers',[i*.125 for i in range(10000)]),
                 ('escaped',{'x':('a'*256+'\n')*4096})]:
    bench(name,value(obj),lambda b:json_out(obj,b),lambda:value(obj))

rows = [(i,'Heath & Quill '+str(i)) for i in range(1000)]
words = ['['+'a'*1024+']' for _ in range(999)] + ['[🐈]']
for name,seq,is_table in [('row',rows[:1],True),('table',rows,True),('slices',['[abc]']*1000,False),
                           ('emoji',words,False),('dense',['['+'🐈'*128+']']*1000,False),
                           ('mixed',['['+'🐈'*127+'x]']*1000,False)]:
    make = table if is_table else slices
    bench(name,make(seq),lambda b:assemble(seq,is_table,b),lambda:make(seq))

for name,fields,items,doc in [('small_page',['[ok]'],rows[:1],tiny),
                              ('page',words,rows,records),
                              ('large_page',words*4,rows*8,records*4)]:
    def build():
        return text('A:')+slices(fields)+text('\n')+table(items)+text('\n')+value(doc)
    def special(b):
        if b:
            return b''.join((b'A:',assemble(fields,False,True),b'\n',assemble(items,True,True),
                             b'\n',json_out(doc,True)))
        return ''.join(('A:',assemble(fields,False,False),'\n',assemble(items,True,False),
                        '\n',json_out(doc,False)))
    bench(name,build(),special,build)
