"""Keep prior explicit producer performance visible beside the stock ensemble."""
import csv
import gc
import importlib.util
import json
from pathlib import Path
import random
import sys
import time
import tracemalloc

from _common import cave_prompt
import weave
from bench_format_fields import capture
from ensemble import json_samples


def cases(v5):
    plan = weave.compile('[turn {:03d} | room {:03d}] >>> ')
    pairs = capture()
    yield 'prompt', len(pairs), {
        'stock': lambda i: f'[turn {pairs[i][0]:03d} | room {pairs[i][1]:03d}] >>> '.encode(),
        'weave': lambda i: plan.render_utf8(pairs[i][0], pairs[i][1]),
        'native': lambda i: cave_prompt(True, pairs[i][0], pairs[i][1]),
    }
    for key, obj in json_samples().items():
        if v5.try_utf8(obj) is None:
            raise ValueError('unsupported v5 case ' + key)
        yield 'json_' + key, 2048 if key.startswith('empty') else 8, {
            'stock': lambda i: json.dumps(obj, ensure_ascii=False).encode(),
            'v5': lambda i: v5.try_utf8(obj),
        }


def main(path, seed, *only):
    spec = importlib.util.spec_from_file_location('_json', Path(path) / 'split.so')
    v5 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v5)
    rng = random.Random(int(seed))
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['case', 'method', 'round', 'ns', 'peak'])
    for name, n, methods in cases(v5):
        if only and name not in only:
            continue
        peaks = {}
        for label, fn in methods.items():
            for i in range(n):
                if fn(i) != methods['stock'](i):
                    raise ValueError((name, label, i))
            tracemalloc.start()
            result = fn(0)
            peaks[label] = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            del result
        for turn in range(9):
            for label in rng.sample(list(methods), len(methods)):
                fn = methods[label]
                gc.collect(0)
                repeat = 32 if only else (12 if n > 100 else 2)
                start = time.process_time_ns()
                for _ in range(repeat):
                    for i in range(n):
                        fn(i)
                elapsed = time.process_time_ns() - start
                out.writerow([name, label, turn, round(elapsed/(repeat*n), 2), peaks[label]])


if __name__ == '__main__':
    main(*sys.argv[1:])
