"""Read diagnostic-only markers, never use the instrumented binary for time."""
import csv
import os
import subprocess
import sys


def run():
    from workloads import cases
    for name, fn in cases():
        for _ in range(3):
            fn()
        os.write(2, b'@' + name.encode() + b':')
        data = fn()
        os.write(2, b';')
        del data


if __name__ == '__main__':
    if len(sys.argv) == 1:
        run()
    else:
        out = csv.writer(sys.stdout, lineterminator='\n')
        out.writerow(['case', 'build', 'substring_path', 'long_alloc', 'medium',
                      'compact_result', 'long_malloc', 'native_requests', 'boxed_requests', 'pipeline_tagged_fields'])
        for label, path in zip(('milestone', 'pipeline'), sys.argv[1:], strict=True):
            buf = subprocess.run([path, '-X', 'pycache_prefix=' + os.environ['CACHES'] +
                                  '/field-diag-' + label, __file__],
                                 env=dict(os.environ, WEAVE_COUNT='1'),
                                 stderr=subprocess.PIPE, check=True).stderr
            parts = buf.split(b'@')[1:]
            assert len(parts) == 10
            for part in parts:
                name, events = part.split(b':', 1)
                events = events.split(b';')[0]
                assert set(events) <= set(b'SLMCATFR')
                out.writerow([name.decode(), label, *(events.count(c) for c in b'SLMCATFR')])
