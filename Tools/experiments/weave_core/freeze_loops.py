"""Check every step independently before hashing fixtures. Never overwrite on test."""
from hashlib import sha256
from math import comb
from pathlib import Path
import json
import sys
import loop_cases as loops


def nearest(n, d):
    q, r = divmod(abs(n), d)
    q += 2*r > d or (2*r == d and q % 2 == 1)
    return -q if n < 0 else q


def reference(fn, args):
    if fn is loops.bubble_sort:
        return sorted(args[0])
    if fn is loops.fibonacci:
        return [sum(comb(i-k, k) for k in range(i//2+1)) for i in range(args[0])]
    if fn is loops.pid:
        x, p, i, d = args
        return [(p+d)*e + i*sum(x[:j+1]) - (d*x[j-1] if j else 0)
                for j, e in enumerate(x)]
    if fn is loops.recurrent_net:
        samples, matrix = args
        state = (0, 0)
        out = []
        for sample in samples:
            state = tuple(max(0, sum(a*b for a,b in zip(row, state))+bias)//8
                          for row,bias in zip(matrix,(sample,-sample)))
            out.append(state)
        return out
    if fn is loops.portfolio:
        loans, count = args
        paths = [reference(loops.mortgage, (v, p, r, count)) for v,r,p in loans]
        return list(map(sum, zip(*paths)))
    value = args[0]
    if fn is loops.moving_average:
        offsets = (s*args[2] for s in args[1])
        factor = 1-args[2]
    else:
        if fn is loops.cooling:
            factor, offset = args[2], args[1]*(1-args[2])
        elif fn is loops.population:
            factor, offset = 1+args[1], 0
        else:
            factor = 1+args[2]
            offset = -args[1] if fn is loops.mortgage else args[1]
        offsets = [offset]*args[-1]
    out = []
    for offset in offsets:
        v = value * factor + offset
        value = nearest(v.numerator, v.denominator)
        out.append(value)
    return out


def digest(obj):
    return sha256(repr(obj).encode()).hexdigest()


def manifest():
    data = {'source': sha256(Path(loops.__file__).read_bytes()).hexdigest()}
    for split, fn, args in loops.cases():
        expected = reference(fn, args)
        actual = fn(*args)
        assert actual == expected and digest(actual) == digest(expected), fn.__name__
        data[fn.__name__] = dict(split=split, inputs=digest(args),
                                 outputs=digest(expected), length=len(expected))
    return data


if __name__ == '__main__':
    data = manifest()
    if sys.argv[1:] == ['--print']:
        print(json.dumps(data, indent=2))
    else:
        assert data == json.loads(Path(__file__).with_name('loop_manifest.json').read_text())
        print(len(data)-1, 'cases,', sum(v['length'] for k,v in data.items()
                                        if k != 'source'), 'output items verified')
