"""Measure reuse and allocator traffic outside the timing comparison."""
import csv
from functools import lru_cache
import gc
import sys
from _requests import measure
from terminaltexteffects.utils import colorterm as ct
from terminaltexteffects.engine.animation import CharacterVisual
from probe import check, prepare, render

original = ct._hex_to_int, ct._color
symbol = CharacterVisual.format_symbol
colors = []
symbols = []


def observe(*args):
    colors.append(args)
    return original[1](*args)


def visual(self):
    s = symbol(self)
    symbols.append(s)
    return s


frames = prepare()
ct._color = observe
CharacterVisual.format_symbol = visual
check(render(frames))
ct._color = original[1]
CharacterVisual.format_symbol = symbol
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(['unit', 'distinct', 'capacity', 'hits', 'misses'])
for label, seq in [('color', colors), ('symbol', symbols)]:
    for n in (1, 2, 4, 8, 12, 16, 32, 64, 128, 256, 512):
        lookup = lru_cache(n)(lambda x: x)
        for x in seq:
            lookup(x)
        out.writerow([label, len(set(seq)), n, *lookup.cache_info()[:2]])

with open(sys.argv[1], 'w') as fp:
    w = csv.writer(fp, lineterminator='\n')
    w.writerow(['variant', 'round', 'requests_64', 'requested_bytes_64'])
    for i in range(3):
        for mode in ('plain', 'hex', 'ansi'):
            frames = prepare()
            if mode == 'hex':
                ct._hex_to_int = lru_cache(16)(original[0])
            if mode == 'ansi':
                ct._color = lru_cache(16)(original[1])
            gc.collect(0)
            data, calls, size = measure(lambda: render(frames))
            ct._hex_to_int, ct._color = original
            check(data)
            w.writerow([mode, i, calls, size])
            del data
