"""Compare current and peak traced allocations for unused definitions."""
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory


def cases():
    header = Path(__file__).with_name('accountant.py').read_text().split('if __name__')[0]
    yield 'unused', header
    for mib in (1, 8):
        yield f'{mib}MiB', ('#' + 'x'*1022 + '\n')*(mib*1024) + header
    yield '1000defs', ''.join(f'def f{i}(a): return a + {i}\n' for i in range(1000))


if __name__ == '__main__':
    with TemporaryDirectory() as folder:
        path = Path(folder) / 'memory.py'
        for name, source in cases():
            path.write_text(source + '\nimport _tracemalloc as t\nprint(*t.get_traced_memory())\n')
            for flags in ([], ['-X', 'weave=on']):
                args = [sys.executable, '-I', '-S', '-X', 'tracemalloc=1', *flags, path]
                rows = [map(int, subprocess.check_output(args).split()) for _ in range(5)]
                print(name, flags, *map(median, zip(*rows)))
