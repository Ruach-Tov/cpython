"""Linux co-runner experiment. Use two extension paths or omit for native."""
import argparse
import ctypes
import json
import multiprocessing as mp
import os
import time

from bench_json_segments import payload


def encode(cpu, gate, queue, ext, rate):
    import importlib.util
    os.sched_setaffinity(0, {cpu})
    if ext:
        spec = importlib.util.spec_from_file_location('_json', ext)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        json.encoder.c_make_encoder = mod.make_encoder
        json.encoder.encode_basestring_ascii = mod.encode_basestring_ascii
        json.encoder.encode_basestring = mod.encode_basestring
    data, _ = payload('distinct')
    for _ in range(2):
        json.dumps(data, ensure_ascii=False)
    gate.wait(30)
    start = time.monotonic()
    count = 0
    while time.monotonic() - start < 0.8:
        json.dumps(data, ensure_ascii=False)
        count += 1
        if rate:
            delay = start + count / rate - time.monotonic()
            if delay > 0:
                time.sleep(delay)
    queue.put(count / (time.monotonic() - start))


def trial(ext, workers, cpus, rate):
    ctx = mp.get_context('spawn')
    gate = ctx.Barrier(workers + 1)
    queue = ctx.Queue()
    children = [ctx.Process(target=encode, args=(cpu, gate, queue, ext, rate))
                for cpu in cpus[:workers]]
    for p in children:
        p.start()
    os.sched_setaffinity(0, {cpus[-1]})
    size = 64 * 1024**2
    src = ctypes.create_string_buffer(size)
    dst = ctypes.create_string_buffer(size)
    ctypes.memmove(dst, src, size)
    gate.wait(30)
    time.sleep(0.05)
    start = time.monotonic()
    count = 0
    while time.monotonic() - start < 0.6:
        ctypes.memmove(dst, src, size)
        count += 1
    gb_s = count * size / (time.monotonic() - start) / 1e9
    docs = sum(queue.get(timeout=30) for _ in children)
    for p in children:
        p.join()
        if p.exitcode:
            raise RuntimeError(p.exitcode)
    os.sched_setaffinity(0, cpus)
    print(json.dumps(dict(module=ext, workers=workers, GB_s=gb_s, target=rate,
                          docs_s=docs)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--extensions', nargs='+', default=[None])
    parser.add_argument('--repeat', type=int, default=9)
    parser.add_argument('--rate', type=int, default=0,
                        help='Target documents/s per worker (0 for unlimited)')
    args = parser.parse_args()
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) < 5:
        raise SystemExit('Requires at least five CPUs')
    for i in range(args.repeat):
        jobs = [(None, 0)] + [(ext, 4) for ext in args.extensions]
        for ext, workers in jobs[i % len(jobs):] + jobs[:i % len(jobs)]:
            trial(ext, workers, cpus, args.rate)
