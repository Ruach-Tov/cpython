"""Compare compiling trusted source with ordinary exec, including parsing."""
import gc, json, statistics, time
from cases import SOURCE
from projection import compile_source

def ordinary(source):
    scope = {'json': json}
    exec(compile(source, '<projection>', 'exec'), scope)
    return scope['invoice']

def measure(fn):
    gc.collect()
    start = time.process_time_ns()
    for _ in range(100):
        fn(SOURCE)
    return (time.process_time_ns()-start)/100000

plain, opt = [], []
gc.disable()
try:
    for i in range(31):
        if i%2:
            plain.append(measure(ordinary))
            opt.append(measure(compile_source))
        else:
            opt.append(measure(compile_source))
            plain.append(measure(ordinary))
finally:
    gc.enable()
    gc.collect()
print('median microseconds ordinary, opt-in, paired difference')
print(statistics.median(plain), statistics.median(opt),
      statistics.median(b-a for a,b in zip(plain,opt)))
