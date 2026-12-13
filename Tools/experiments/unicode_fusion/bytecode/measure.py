"""Run under each interpreter. Use the original development inputs."""
import csv
import dis
import gc
import hashlib
from pathlib import Path
import sys
from time import process_time_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ensemble import development, memory, peak


def cases():
    yield from development()
    a, b = 'turn', 'room'
    yield 'strings', 8192, lambda i: f'[{a} | {b}]'.encode()
    yield 'one', 8192, lambda i: f'[{i:04d}]'.encode()
    yield 'default', 8192, lambda i: f'[{i}]'.encode()
    yield 'float', 8192, lambda i: f'[{x}]'.encode() if (x := i / 7) else b'[0.0]'


def coverage(batch):
    mon = sys.monitoring
    found = [0, 0]

    def count(code, offset):
        op = dis.opname[code.co_code[offset]]
        if op == 'BUILD_WEAVE':
            found[0] += 1
        elif op == 'WEAVE_FIELD':
            found[1] += 1
        else:
            return mon.DISABLE

    mon.use_tool_id(2, 'weave')
    try:
        mon.register_callback(2, mon.events.INSTRUCTION, count)
        mon.set_events(2, mon.events.INSTRUCTION)
        data = batch()
    finally:
        mon.set_events(2, 0)
        mon.register_callback(2, mon.events.INSTRUCTION, None)
        mon.free_tool_id(2)
    return data, found


def digest(data):
    h = hashlib.sha256()
    for x in data:
        h.update(len(x).to_bytes(8, 'big'))
        h.update(x)
    return h.hexdigest()


def run(mode, rounds):
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['case', 'round', 'n', 'sha256', 'first', 'second'])
    refs = {}
    for j in range(-1, rounds):
        for name, n, fn in cases():
            def batch():
                return [fn(i) for i in range(n)]

            gc.collect(0)
            if j == -1:
                data = batch()
            elif mode == 'cpu':
                repeats = 32 if name == 'prompt' else 4 if n >= 128 else 1
                start = process_time_ns()
                for _ in range(repeats):
                    data = batch()
                    if _ + 1 != repeats:
                        del data
                stats = [(process_time_ns()-start)/(repeats*n), repeats]
            elif mode == 'coverage':
                data, stats = coverage(batch)
            else:
                data, stats = (memory if mode == 'memory' else peak)(batch, fn, n)
            sha = digest(data)
            if sha != refs.setdefault(name, sha):
                raise ValueError(name)
            if j >= 0:
                writer.writerow([name, j, n, sha, *stats])
                sys.stdout.flush()
            del data


if __name__ == '__main__':
    run(sys.argv[1], int(sys.argv[2]))
