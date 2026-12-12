"""Run with a built interpreter. Optional extension path for A/B testing."""
import argparse
import gc
import importlib.util
import json
import multiprocessing as mp
import os
import statistics
import time


def payload(case):
    if case == 'prefix':
        return ['x' * (16 * 1024**2), 'b' * 4096], 5
    if case == 'balanced':
        return ['x' * (8 * 1024**2), 'b' * (8 * 1024**2)], 4
    if case == 'many':
        return ['x' * (1024**2)] + [str(i).zfill(4096) for i in range(3840)], 4
    if case == 'prefix_wide':
        return ['x' * (8 * 1024**2), 'b' * 4096, '🐈'], 2
    if case == 'small':
        return {'id': 123, 'name': 'Alice', 'info': [None, True, 123.5]}, 30000
    if case == 'records':
        return [{'name': 'Café', 'value': 3.14159, 'id': 12345}] * 50000, 2
    if case == 'escaped':
        return ['a' * 4095 + '\n'] * 2048, 3
    if case == 'mixed_distinct':
        return ['x' * 4096] + [str(i).zfill(256) for i in range(32768)], 3
    if case == 'mixed':
        return ['x' * 4096] + ['y' * 256] * 32768, 3
    if case == 'nested':
        return [{'s': str(i).zfill(4096)} for i in range(4096)], 3
    if case == 'nested_sparse':
        return [{'s': 'x' * 4096}] * 2 + [{'s': str(i).zfill(256)} for i in range(32768)], 3
    if case == 'distinct':
        return [str(i).zfill(4096) for i in range(4096)], 3
    if case == 'big':
        return ['x' * (1024 * 1024)] * 16, 3
    if case == 'medium':
        return ['x' * 4096] * 256, 40
    values = ['x' * 4096] * 4096
    if case == 'late':
        values.append('🐈')
    return values, 3


def worker(case, cpu, barrier, queue, extension):
    if cpu is not None:
        os.sched_setaffinity(0, {cpu})
    if extension:
        spec = importlib.util.spec_from_file_location('_json', extension)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        json.encoder.c_make_encoder = mod.make_encoder
        json.encoder.encode_basestring_ascii = mod.encode_basestring_ascii
        json.encoder.encode_basestring = mod.encode_basestring
    data, count = payload(case)
    ascii_only = case == 'ascii'
    gc.disable()
    for _ in range(2):
        length = len(json.dumps(data, ensure_ascii=ascii_only))
    barrier.wait(timeout=60)
    start = time.perf_counter_ns()
    for _ in range(count):
        json.dumps(data, ensure_ascii=ascii_only)
    queue.put((start, time.perf_counter_ns(), count, length))


def measure(case, workers, extension):
    ctx = mp.get_context('spawn')
    barrier = ctx.Barrier(workers)
    queue = ctx.Queue()
    cpus = (sorted(os.sched_getaffinity(0)) if hasattr(os, 'sched_setaffinity')
            else [None] * workers)
    if len(cpus) < workers:
        raise ValueError('More workers than available CPUs')
    processes = [ctx.Process(target=worker, args=(case, cpu, barrier, queue, extension))
                 for cpu in cpus[:workers]]
    for p in processes:
        p.start()
    results = [queue.get(timeout=120) for _ in processes]
    for p in processes:
        p.join()
        if p.exitcode:
            raise RuntimeError(p.exitcode)
    elapsed = max(r[1] for r in results) - min(r[0] for r in results)
    return elapsed / sum(r[2] for r in results) / 1e6


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--extensions', nargs='+', default=[None])
    parser.add_argument('--workers', type=int, default=1)
    parser.add_argument('--repeat', type=int, default=7)
    parser.add_argument('cases', nargs='+', choices=[
        'prefix', 'balanced', 'many', 'prefix_wide', 'small', 'records', 'escaped', 'mixed', 'distinct', 'big',
        'nested', 'nested_sparse', 'mixed_distinct', 'medium', 'late', 'ascii', 'plain'])
    args = parser.parse_args()
    for case in args.cases:
        times = {ext: [] for ext in args.extensions}
        for i in range(args.repeat):
            order = args.extensions[::-1] if i % 2 else args.extensions
            for ext in order:
                times[ext].append(measure(case, args.workers, ext))
        for ext, samples in times.items():
            print(json.dumps(dict(case=case, workers=args.workers, module=ext,
                                  ms_per_doc=statistics.median(samples),
                                  samples=samples)), flush=True)
