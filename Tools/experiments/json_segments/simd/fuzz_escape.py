"""Differential tests for compatibility variants, including width transitions."""
import argparse
import gc
import json
import random

from bench_escape import encode, load


def documents(rng, count):
    alphabets = ['A', 'é', '猫', '🐈', '\ud800', '\udfff', '\x7f']
    escapes = ['\n', '\r', '\t', '\x00', '\b', '\f', '"', '\\', '']
    lengths = [0, 1, 127, 128, 4095, 4096, 4097, 32768, 32769, 65537]
    for _ in range(count):
        size = rng.choice(lengths)
        unit = rng.choice(alphabets) * rng.randrange(1, 33) + rng.choice(escapes)
        x = (unit * (1 + size // len(unit)))[:size]
        y = rng.choice(alphabets) * 4096 + rng.choice(escapes)
        yield ['a' * 4096 + '\n', x, x, {y: [x, y, True, None]}, y, x,
               rng.choice(alphabets)]


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('modules', nargs='+')
    parser.add_argument('--count', type=int, default=300)
    args = parser.parse_args()
    mods = [load(path) for path in args.modules]
    for i, data in enumerate(documents(random.Random(71), args.count)):
        for ascii_only in (True, False):
            expected = json.dumps(data, ensure_ascii=ascii_only)
            for mod in mods:
                assert encode(mod, data, ascii_only) == expected, (i, mod)
    gc.collect()
    print('passed', args.count * len(mods) * 2)
