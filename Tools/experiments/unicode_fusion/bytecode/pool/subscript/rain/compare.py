"""Process CPU of complete frames, isolated diagnostic caches, paired by round."""
import csv
import os
from pathlib import Path
import random
from statistics import median
import subprocess
import sys
from time import process_time_ns

post = os.environ.get('POST') == '1'
isolated = post or os.environ.get('ISOLATED') == '1'
variants = ('stock', 'indexed', 'hex', 'ansi')
if post:
    variants = ('indexed', 'split', 'post')
elif isolated:
    variants += ('stock_hex', 'stock_ansi')
cpus = range(1, 6)
rounds = 12


def format_color(location, rgb):
    return f"\x1b[{location};2;{rgb[0]};{rgb[1]};{rgb[2]}m"


def worker(build):
    import dis
    import gc
    from functools import lru_cache
    from probe import prepare, render, check
    from terminaltexteffects.utils import colorterm as ct
    if ('BUILD_WEAVE' in dis.opmap) != (build == 'indexed'):
        raise ValueError(build)
    if build == 'indexed' and 'WEAVE_SUBSCR' in dis.opmap:
        raise ValueError('expected deferred only')
    original = ct._hex_to_int, ct._color
    check(render(prepare()))
    print('ready', flush=True)
    for line in sys.stdin:
        mode = line.strip()
        frames = prepare()
        cache = None
        if mode == 'hex':
            cache = ct._hex_to_int = lru_cache(16)(original[0])
        if mode == 'ansi':
            cache = ct._color = lru_cache(16)(original[1])
        if mode in ('split', 'post'):
            if mode == 'post':
                cache = lru_cache(16)(format_color)
            formatter = cache or format_color

            def split(code, location):
                if type(code) is str:
                    return formatter(location, ct._hex_to_int(code))
                return original[1](code, location)

            ct._color = split
        gc.collect(0)
        start = process_time_ns()
        data = render(frames)
        elapsed = process_time_ns() - start
        ct._hex_to_int, ct._color = original
        check(data)
        del data
        hits, misses = cache.cache_info()[:2] if cache else (0, 0)
        print(elapsed, hits, misses, flush=True)


def run():
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['cpu', 'round', 'position', 'variant', 'ns_64', 'hits', 'misses'])
    for cpu in cpus:
        rng = random.Random(531 + cpu)
        procs = {}
        try:
            for label in (variants if isolated else variants[:2]):
                build = 'stock' if label.startswith('stock') else 'indexed'
                key = 'CONTROL' if build == 'stock' else 'TRIAL'
                procs[label] = subprocess.Popen(['taskset', '-c', str(cpu), os.environ[key],
                    '-X', 'pycache_prefix=' + os.environ['CACHES'] + '/' + label,
                    str(Path(__file__).resolve()), 'worker', build],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            for p in procs.values():
                if p.stdout.readline().strip() != 'ready':
                    raise RuntimeError('worker startup')
            for j in range(-1, rounds):
                if j < 0 or j % len(variants) == 0:
                    order = rng.sample(variants, len(variants))
                else:
                    order = order[1:] + order[:1]
                for pos, variant in enumerate(order):
                    p = procs[variant if isolated else ('stock' if variant == 'stock' else 'indexed')]
                    print(variant.removeprefix('stock_'), file=p.stdin, flush=True)
                    ns, hits, misses = p.stdout.readline().split()
                    if j >= 0:
                        out.writerow([cpu, j, pos, variant, ns, hits, misses])
            for p in procs.values():
                p.stdin.close()
                if p.wait():
                    raise RuntimeError()
        finally:
            for p in procs.values():
                if p.poll() is None:
                    p.kill()
                p.wait()


def summary(path):
    with open(path) as fp:
        rows = list(csv.DictReader(fp))
    values = {(r['variant'], int(r['cpu']), int(r['round'])): int(r['ns_64']) for r in rows}
    if len(values) != len(cpus)*rounds*len(variants):
        raise ValueError('incomplete')
    out = csv.writer(sys.stdout, lineterminator='\n')
    refs = ('stock', 'indexed', 'hex', 'stock_ansi', 'stock_hex') if isolated else variants[:-1]
    if post:
        refs = ('indexed', 'split')
    out.writerow(['variant', 'us_per_frame'] + [col for k in refs for col in ('vs_' + k, 'low', 'high')])
    for label in variants:
        row = [label, round(median(v for (k, _, _), v in values.items() if k == label)/64000, 2)]
        for baseline in refs:
            ratios = [median(values[baseline,c,j]/values[label,c,j] for j in range(rounds))
                      for c in cpus]
            row.extend(round(fn(ratios), 4) for fn in (median, min, max))
        out.writerow(row)


if __name__ == '__main__':
    if len(sys.argv) == 1:
        run()
    elif sys.argv[1] == 'worker':
        worker(sys.argv[2])
    else:
        summary(sys.argv[1])
