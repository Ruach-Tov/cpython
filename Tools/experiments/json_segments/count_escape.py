"""Count temporary escape allocations in separate, untimed compatibility builds."""
import ctypes
import json
from pathlib import Path

from bench_escape import CASES, encode, load, payload
from build_compat import build


def instrument(name):
    source = Path(name + '.c').read_text()
    init = 'unsigned long long temps[2];\n'
    for char in ('127', 'maxchar'):
        line = f'rval = PyUnicode_New(output_size, {char});'
        assert source.count(line) == 1
        source = source.replace(line, line + '''
    if (rval != NULL) {
        temps[0]++;
        temps[1] += output_size * PyUnicode_KIND(rval);
    }''')
    target = name + '_count'
    build(target, init + source)
    path = './' + target + '.so'
    mod = load(path)
    counts = (ctypes.c_ulonglong * 2).in_dll(ctypes.PyDLL(path), 'temps')
    for case in CASES:
        data = payload(case)
        ascii_only = case in ('unicode', 'ascii')
        counts[0] = counts[1] = 0
        result = encode(mod, data, ascii_only)
        assert result == json.dumps(data, ensure_ascii=ascii_only)
        print(json.dumps(dict(module=name, case=case, allocations=counts[0],
                              temporary_payload_bytes=counts[1])))


if __name__ == '__main__':
    for variant in ('new312', 'final312'):
        instrument(variant)
