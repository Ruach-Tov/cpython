"""Stock CPython 3.12 screen and line workload discovery. No terminal required."""
from collections import Counter
import csv
import dis
import hashlib
import math
import random
from statistics import median
import sys
from time import process_time_ns

import asciichartpy
from asciimatics.renderers import Fire
import plotille
from pyfiglet import Figlet
from terminaltexteffects.effects.effect_matrix import Matrix
from tqdm import tqdm


def workloads():
    fig = Figlet(font='standard', width=80)
    series = [[10 * math.sin((x + n) / 7) for x in range(68)] for n in range(16)]
    yield 'tqdm', 128, lambda i: tqdm.format_meter(
        i + 1, 200, 0.12 * (i + 1), ncols=80, prefix='Weave')
    yield 'figlet', 16, lambda i: fig.renderText('Weave ' + str(i))
    yield 'chart', 16, lambda i: asciichartpy.plot(series[i], {'height': 20})
    yield 'braille', 16, lambda i: plotille.plot(
        range(68), series[i], width=64, height=20)
    random.seed(42)
    fire = Fire(24, 80, 'X' * 72, 0.8, 20, 256)
    yield 'fire', 16, lambda i: '\n'.join(fire.rendered_text[0])
    random.seed(42)
    effect = Matrix('WEAVE')
    config = effect.terminal_config
    config.canvas_width, config.canvas_height = 80, 24
    config.ignore_terminal_dimensions = True
    config.frame_rate = 0
    effect.effect_config.rain_time = 0
    frames = iter(effect)
    yield 'matrix', 64, lambda i: next(frames)


def profile(n, fn):
    counts = Counter()
    mon = sys.monitoring
    tool = mon.PROFILER_ID

    def opcode(code, offset):
        op = dis.opname[code.co_code[offset]]
        if op not in ('FORMAT_VALUE', 'BUILD_STRING'):
            return mon.DISABLE
        counts[op] += 1
        if op == 'FORMAT_VALUE':
            counts[(code.co_filename.split('/')[-1], code.co_qualname)] += 1

    def call(code, offset, func, first):
        if func is str.format or func is str.join:
            counts[func.__name__] += 1
        elif type(func) is type(''.join) and type(func.__self__) is str:
            counts[func.__name__] += 1

    for _ in range(32):
        fn(0)
    mon.use_tool_id(tool, 'screen')
    try:
        mon.register_callback(tool, mon.events.INSTRUCTION, opcode)
        mon.register_callback(tool, mon.events.CALL, call)
        mon.set_events(tool, mon.events.INSTRUCTION | mon.events.CALL)
        data = [fn(i).encode() for i in range(n)]
    finally:
        mon.set_events(tool, 0)
        mon.register_callback(tool, mon.events.INSTRUCTION, None)
        mon.register_callback(tool, mon.events.CALL, None)
        mon.free_tool_id(tool)
    return data, counts


def main():
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['name', 'outputs', 'bytes_per_output', 'us_per_output',
                     'FORMAT_VALUE', 'BUILD_STRING', 'format', 'join', 'sha256'])
    samples = {}
    for _ in range(5):
        for name, n, fn in workloads():
            for _ in range(32):
                fn(0)
            start = process_time_ns()
            data = [fn(i).encode() for i in range(n)]
            cost = (process_time_ns() - start) / n / 1000
            ref, times = samples.setdefault(name, (data, []))
            if data != ref:
                raise ValueError(name)
            times.append(cost)
    for name, n, fn in workloads():
        data, counts = profile(n, fn)
        for key, count in counts.most_common():
            if isinstance(key, tuple):
                print(name, *key, count, file=sys.stderr)
        ref, times = samples[name]
        if data != ref:
            raise ValueError(name)
        digest = hashlib.sha256()
        for frame in data:
            digest.update(len(frame).to_bytes(8, 'big'))
            digest.update(frame)
        writer.writerow([name, n, round(sum(map(len, data))/n, 1), round(median(times), 2),
                         *(counts[k] for k in ('FORMAT_VALUE', 'BUILD_STRING', 'format', 'join')),
                         digest.hexdigest()])


if __name__ == '__main__':
    main()
