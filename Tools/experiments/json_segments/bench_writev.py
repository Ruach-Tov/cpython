"""Compare blocking descriptor sinks on Linux. Use private, unbuffered fds."""
import argparse
import importlib.util
import json
import os
import statistics
import time


def write_all(fd, data):
    calls = 0
    while data:
        n = os.write(fd, data)
        calls += 1
        if n == 0:
            raise OSError('write made no progress')
        if n == len(data):
            break
        data = memoryview(data)[n:]
    return calls


def drain(fd, batch, writev=os.writev):
    calls = 0
    while batch:
        n = writev(fd, batch)
        calls += 1
        if n == 0:
            raise OSError('writev made no progress')
        i = 0
        while i < len(batch) and n >= len(batch[i]):
            n -= len(batch[i])
            i += 1
        if i == len(batch):
            break
        batch = batch[i:]
        if n:
            batch[0] = memoryview(batch[0])[n:]
    return calls


def write_fragments(fd, chunks):
    limit = os.sysconf('SC_IOV_MAX')
    batch = []
    size = calls = 0
    for block in chunks:
        if not block:
            continue
        batch.append(block)
        size += len(block)
        if len(batch) >= limit or size >= 4 * 1024**2:
            calls += drain(fd, batch)
            batch = []
            size = 0
    return calls + drain(fd, batch)


def dump_utf8(fd, obj):
    """Incremental JSON. Errors may leave a partial document in the sink."""
    chunks = json.JSONEncoder(ensure_ascii=False).iterencode(obj)
    return write_fragments(fd, (s.encode('utf-8') for s in chunks))


def extension(path):
    spec = importlib.util.spec_from_file_location('_json', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def encode(mod, data):
    return mod.make_encoder({}, None, mod.encode_basestring, None,
                            ': ', ', ', False, False, True)(data, 0)[0]


def check():
    dest = bytearray()

    def partial(fd, pieces):
        block = b''.join(pieces)[:3]
        dest.extend(block)
        return len(block)

    drain(-1, [b'ab', b'cdefgh', b'ijk', b'l'], partial)
    assert dest == b'abcdefghijkl'


def benchmark(data, fragment_module=None, encoder_module=None):
    expected = json.dumps(data, ensure_ascii=False).encode('utf-8')
    if fragment_module:
        def fragments():
            parts = encode(fragment_module, data)
            assert isinstance(parts, list)
            return (s.encode('utf-8') for s in parts)
    else:
        def fragments():
            return (s.encode('utf-8') for s in
                    json.JSONEncoder(ensure_ascii=False).iterencode(data))

    pieces = list(fragments())
    assert b''.join(pieces) == expected
    fd = os.memfd_create('json-bench')
    tests = {
        'join': lambda: write_all(fd, b''.join(pieces)),
        'separate': lambda: sum(write_all(fd, p) for p in pieces),
        'vector': lambda: write_fragments(fd, pieces),
        'encode_join': lambda: write_all(fd, b''.join(fragments())),
        'encode_separate': lambda: sum(write_all(fd, p) for p in fragments()),
        'encode_vector': lambda: write_fragments(fd, fragments()),
    }
    if encoder_module:
        tests['encode_str'] = lambda: write_all(
            fd, encode(encoder_module, data).encode('utf-8'))
    times = {name: [] for name in tests}
    counts = {}
    try:
        for name, fn in tests.items():
            os.ftruncate(fd, 0)
            os.lseek(fd, 0, 0)
            counts[name] = fn()
            assert os.pread(fd, len(expected) + 1, 0) == expected
        names = list(tests)
        for i in range(21):
            offset = i % len(names)
            for name in names[offset:] + names[:offset]:
                os.lseek(fd, 0, 0)
                start = time.perf_counter_ns()
                tests[name]()
                times[name].append((time.perf_counter_ns() - start) / 1e6)
        print(json.dumps(dict(bytes=len(expected), fragments=len(pieces),
                              calls=counts, medians_ms={
                                  k: statistics.median(v) for k, v in times.items()
                              })), flush=True)
    finally:
        os.close(fd)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--modules', nargs=2)
    args = parser.parse_args()
    mods = [extension(p) for p in args.modules] if args.modules else []
    check()
    for size in [4096, 65536, 1024**2]:
        data = [{'s': str(i).zfill(size)} for i in range(16 * 1024**2 // size)]
        benchmark(data, *mods)
