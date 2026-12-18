"""Synthetic workloads frozen before implementing the moments recognizer."""


def dispersion(values):
    return sum((x - y) ** 2 for x in values for y in values)


def exposure(weights):
    total = 0
    for a in weights:
        for b in weights:
            total += a * b
    return total


def offset(xs):
    return sum(3*x*x - 2*x*y + 5 for x in xs for y in xs)


def fourth_gap(samples):
    return sum((left - right)**4 for left in samples for right in samples)


def feature_kernel(features):
    return sum((1 + u*v)**3 for u in features for v in features)


def calibration(errors):
    value = 0
    for a in errors:
        for b in errors:
            value += (2*a - b + 7)**2
    return value


def antisymmetric(points):
    return sum((i - j)**3 for i in points for j in points)


def absolute(xs):
    return sum(abs(x-y) for x in xs for y in xs)


def filtered(xs):
    return sum(x*y for x in xs for y in xs if x != y)


def mutate(xs):
    total = 0
    for x in xs:
        for y in xs:
            total += x*y
            xs[0] += 1
    return total


def rounded(xs):
    return sum((x-y)**2 for x in xs for y in xs)


DEVELOP = (dispersion, exposure, offset)
HELD = (fourth_gap, feature_kernel, calibration, antisymmetric)
CONTROLS = (absolute, filtered, mutate, rounded)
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
