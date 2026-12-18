"""Strict lower triangles. Freeze expected results using plain Python."""


def dispersion(xs):
    return sum((xs[i]-xs[j])**2 for i in range(len(xs)) for j in range(i))


def exposure(xs):
    total = 0
    for i in range(len(xs)):
        for j in range(i):
            total += xs[i]*xs[j] + 3
    return total


def drift(xs):
    return sum(xs[i]-xs[j] for i in range(len(xs)) for j in range(i))


def fourth_gap(samples):
    return sum((samples[k]-samples[h])**4
               for k in range(len(samples)) for h in range(k))


def kernel(xs):
    return sum((xs[i]*xs[j]+2)**3 for i in range(len(xs)) for j in range(i))


def response(data):
    value = 0
    for row in range(len(data)):
        for col in range(row):
            value += (2*data[row] + data[col] - 3)**2
    return value


def skew(xs):
    return sum((xs[i]-xs[j])**3 for i in range(len(xs)) for j in range(i))


def diagonal(xs):
    return sum(xs[i]*xs[j] for i in range(len(xs)) for j in range(i+1))


def filtered(xs):
    return sum(xs[i]*xs[j] for i in range(len(xs)) for j in range(i) if j % 2)


def index_term(xs):
    return sum(xs[i]*j for i in range(len(xs)) for j in range(i))


def rounded(xs):
    return sum((xs[i]-xs[j])**2 for i in range(len(xs)) for j in range(i))


DEVELOP = (dispersion, exposure, drift)
HELD = (fourth_gap, kernel, response, skew)
CONTROLS = (diagonal, filtered, index_term, rounded)
SIZES = (32, 128, 512, 1024)


def inputs(fn, n):
    if fn is rounded:
        return [1e16, 1.0, -1e16, 0.25] * (n // 4)
    return [(17*i*i + 31*i + 11) % 211 - 105 for i in range(n)]


if __name__ == '__main__':
    import hashlib
    import json
    from pathlib import Path
    print(json.dumps(dict(digest=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                          results={f.__name__: [f(inputs(f, n)) for n in SIZES]
                                   for f in DEVELOP + HELD + CONTROLS}), indent=2))
