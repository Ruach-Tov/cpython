"""Separate timing, allocation and string-lifetime runs. See ENSEMBLE.md."""
import argparse
import csv
import gc
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import tracemalloc


def development():
    import cave_speedrun as cave
    from bench_format_fields import capture
    import screen_probe

    pairs = capture()
    yield 'integer', 4096, lambda i: f'{i:04d}'.encode()

    def prompt(i):
        t, r = pairs[i]
        return f'[turn {t:03d} | room {r:03d}] >>> '.encode()

    yield 'prompt', len(pairs), prompt
    for route in ('long', 'perfect'):
        steps = cave.route(route)
        cave.validate(route, steps)
        blocks = cave.blocks(steps)
        yield 'cave_' + route, 1, lambda i: cave.run(route, steps, blocks, 'cached')[1]

    for name, n, fn in screen_probe.workloads():
        for _ in range(32):
            fn(0)
        yield name, n, lambda i: fn(i).encode()

    for key, obj in json_samples().items():
        yield 'json_' + key, 2048 if key.startswith('empty') else 8, (
            lambda i: json.dumps(obj, ensure_ascii=False).encode())


def json_samples():
    return {
        'records': [{'id': i, 'name': 'item', 'score': i / 8,
                     'active': bool(i % 2), 'tags': []} for i in range(2048)],
        'newlines': '\n' * 131072,
        'newline_field': ['\n' * 131072],
        'emoji_field': ['a' * 131071 + '🐈'],
        'emoji': 'a' * 131071 + '🐈',
        'large_first': ['x' * 262144] + ['a'] * 4096,
        'empty_dict': {}, 'empty_list': [], 'empty_tuple': (),
        'shared': [{}] * 4096, 'distinct': [{} for _ in range(4096)],
    }


def holdouts():
    import logging
    from io import StringIO
    from IPython.lib.pretty import pretty
    from jinja2 import Environment
    from pygments import highlight
    from pygments.lexers import PythonLexer
    from pygments.formatters import TerminalFormatter
    from rich.console import Console
    from rich.table import Table

    records = [dict(id=i, name='Café 🐈', score=i/8) for i in range(18)]
    fmt = logging.Formatter('%(levelname)s %(name)s %(message)s')
    rec = logging.LogRecord('weave', logging.INFO, '', 0, 'step %04d: %s', (), None)

    def log(i):
        rec.args = (i, 'ready')
        return fmt.format(rec).encode()

    yield 'logging', 256, log
    yield 'ipython', 16, lambda i: pretty(records[:i+1], max_width=72).encode()
    template = Environment(autoescape=True).from_string(
        '{% for r in rows %}<li id="{{r.id}}">{{r.name}} &amp; {{r.score}}</li>{% endfor %}')
    yield 'jinja', 32, lambda i: template.render(rows=records).encode()
    lexer, formatter = PythonLexer(), TerminalFormatter()
    source = "def report(name, n):\n    return f'{name}: {n:04d}'\n" * 6
    yield 'pygments', 16, lambda i: highlight(source, lexer, formatter).encode()
    console = Console(file=StringIO(), width=80, force_terminal=True, color_system='standard')
    table = Table('ID', 'Name', 'Score')
    for row in records:
        table.add_row(str(row['id']), row['name'], str(row['score']))

    def rich(i):
        with console.capture() as result:
            console.print(table)
        return result.get().encode()

    yield 'rich', 8, rich


def lifetime(batch, directory):
    report = directory / 'trace'
    edges = directory / 'edges'
    os.environ['STR_REPORT'] = str(report)
    os.environ['STR_EDGES'] = str(edges)
    sys._str_life(True)
    try:
        data = batch()
    finally:
        _, _, lost, _ = sys._str_life(False)
    if lost:
        raise RuntimeError(f'{lost} lost events')
    published = payload = composed = intermediate = source = 0
    for row in csv.reader(report.read_text().splitlines()):
        if row[0] == 'T':
            unresolved, pin = int(row[5]), int(row[8])
        elif row[0] == 'B':
            published += int(row[5])
            payload += int(row[6])
            if row[3] == '1':
                composed += int(row[5])
                intermediate += int(row[6])
    with edges.open() as file:
        for row in csv.reader(file):
            if row[0] == 'E':
                source += int(row[4]) * int(row[5])
    return data, [published, payload, composed, intermediate, source, unresolved, pin]


def memory(batch, fn, n):
    import _requests
    data, calls, volume = _requests.measure(batch)
    return data, [calls, volume]


def peak(batch, fn, n):
    data = [None] * n
    peak_bytes = extra = 0
    tracemalloc.start()
    try:
        for i in range(n):
            tracemalloc.reset_peak()
            base = tracemalloc.get_traced_memory()[0]
            data[i] = fn(i)
            increase = tracemalloc.get_traced_memory()[1] - base
            peak_bytes = max(peak_bytes, increase)
            extra = max(extra, increase - sys.getsizeof(data[i]))
    finally:
        tracemalloc.stop()
    return data, [peak_bytes, extra]


def run(suite, mode, rounds):
    writer = csv.writer(sys.stdout, lineterminator='\n')
    cols = {'time': ['cpu_ns'], 'memory': ['requests', 'requested_bytes'],
            'peak': ['peak', 'peak_less_result'],
            'life': ['published', 'payload', 'compose_only', 'compose_bytes',
                     'edge_bytes', 'unresolved', 'pin_peak']}
    writer.writerow(['case', 'round', 'n', 'output_bytes', 'sha256', *cols[mode]])
    refs = {}
    with tempfile.TemporaryDirectory() as tmp:
        for turn in range(-1, rounds):
            for name, n, fn in suite():
                def batch():
                    return [fn(i) for i in range(n)]

                gc.collect()
                if turn == -1:
                    data = batch()
                elif mode == 'life':
                    data, stats = lifetime(batch, Path(tmp))
                elif mode == 'time':
                    start = time.process_time_ns()
                    data = batch()
                    stats = [time.process_time_ns() - start]
                else:
                    data, stats = (memory if mode == 'memory' else peak)(batch, fn, n)
                digest = hashlib.sha256()
                for item in data:
                    digest.update(len(item).to_bytes(8, 'big'))
                    digest.update(item)
                sha = digest.hexdigest()
                if sha != refs.setdefault(name, sha):
                    raise RuntimeError(f'unstable {name}')
                if turn >= 0:
                    writer.writerow([name, turn, n, sum(map(len, data)), sha, *stats])
                    sys.stdout.flush()
                del data


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('suite', choices=['dev', 'holdout'])
    parser.add_argument('mode', choices=['time', 'life', 'memory', 'peak'])
    parser.add_argument('--rounds', type=int, default=1)
    args = parser.parse_args()
    run(development if args.suite == 'dev' else holdouts, args.mode, args.rounds)
