"""Measure prompt construction on captured Cave inputs, excluding gameplay."""
import csv
import random
import sys
from time import process_time_ns

import cave_speedrun as cave


def capture():
    pairs = []
    original = cave.prompt

    def record(game):
        pairs.append((game.turns, getattr(getattr(game, 'loc', None), 'n', 0)))
        return original(game)

    steps = cave.route('long')
    cave.validate('long', steps)
    try:
        cave.prompt = record
        cave.run('long', steps, cave.blocks(steps), 'status')
    finally:
        cave.prompt = original
    return pairs


def main():
    from _common import cave_prompt
    from common import render, template

    pairs = capture()
    fmt = '[turn {:03d} | room {:03d}] >>> '
    cases = {
        'str': {
            'fstring': lambda t, r: f'[turn {t:03d} | room {r:03d}] >>> ',
            'format': lambda t, r: fmt.format(t, r),
            'native': lambda t, r: cave_prompt(False, t, r),
            'adapter': lambda t, r: render(template(fmt, t, r)),
        },
        'utf8': {
            'fstring': lambda t, r: f'[turn {t:03d} | room {r:03d}] >>> '.encode(),
            'format': lambda t, r: fmt.format(t, r).encode(),
            'native': lambda t, r: cave_prompt(True, t, r),
            'adapter': lambda t, r: render(template(fmt, t, r), True),
        },
    }
    jobs = []
    for sink, implementations in cases.items():
        for name, fn in implementations.items():
            for t, r in pairs:
                if fn(t, r) != implementations['fstring'](t, r):
                    raise AssertionError((sink, name, t, r))
            jobs.append((sink, name, fn))

    rng = random.Random(42)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['round', 'sink', 'producer', 'prompts', 'ns_each'])
    for i in range(21):
        rng.shuffle(jobs)
        for sink, name, fn in jobs:
            repeat = 4 if name == 'adapter' else 32
            start = process_time_ns()
            for _ in range(repeat):
                for t, r in pairs:
                    fn(t, r)
            elapsed = process_time_ns() - start
            writer.writerow([i, sink, name, len(pairs), round(elapsed / (repeat * len(pairs)), 2)])


if __name__ == '__main__':
    main()
