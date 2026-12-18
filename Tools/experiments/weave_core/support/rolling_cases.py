"""Synthetic moving statistics. Freeze complete output hashes before changes."""


def variance(xs, w):
    return [(w*sum(x*x for x in xs[i-w:i]) - sum(xs[i-w:i])**2)/(w*w)
            for i in range(w, len(xs)+1)]


def covariance(xs, ys, w):
    return [(w*sum(x*y for x, y in zip(xs[i-w:i], ys[i-w:i]))
             - sum(xs[i-w:i])*sum(ys[i-w:i]))/(w*w)
            for i in range(w, len(xs)+1)]


def raw_variance(xs, w):
    return [sum(x**2 for x in xs[i-w:i])/w - (sum(xs[i-w:i])/w)**2
            for i in range(w, len(xs)+1)]


def sample(data, size):
    result = []
    for k in range(len(data)-size+1):
        result.append((size*sum(z**2 for z in data[k:k+size]) -
                       sum(data[k:k+size])**2)/(size*(size-1)))
    return result


def sample_cov(a, b, width):
    return [(width*sum(t*u for u, t in zip(b[j:j+width], a[j:j+width]))
             - sum(a[j:j+width])*sum(b[j:j+width]))/(width*(width-1))
            for j in range(len(a)-width+1)]


def difference_energy(xs, ys, w):
    return [sum((x-y)**2 for x, y in zip(xs[i-w:i], ys[i-w:i]))
            for i in range(w, len(xs)+1)]


def lag(xs, ys, w):
    return [sum(x*y for x, y in zip(xs[i-w:i], ys[i-w+1:i+1]))
            for i in range(w, len(xs)+1)]


def floating(xs, w):
    return [sum(x*x for x in xs[i-w:i])/w - (sum(xs[i-w:i])/w)**2
            for i in range(w, len(xs)+1)]


def centered(xs, w):
    return [sum((x - 0.5)**2 for x in xs[i-w:i]) for i in range(w, len(xs)+1)]


DEVELOP = (variance, covariance, raw_variance)
HELD = (sample, sample_cov, difference_energy)
CONTROLS = (lag, floating, centered)
WIDTHS = (4, 16, 64, 256, 1024)
N = 2048


def inputs(fn, n=N):
    a = [(i*137 + i*i*17) % 4093 - 2046 for i in range(n)]
    if fn is floating:
        return ([x/3 for x in a],)
    if fn.__code__.co_argcount == 3:
        return a, [(i*19 - x*5) % 811 - 405 for i, x in enumerate(a)]
    return (a,)


def digest(data):
    from hashlib import sha256
    return sha256(repr(data).encode()).hexdigest()


if __name__ == '__main__':
    from pathlib import Path
    import json
    print(json.dumps(dict(source=digest(Path(__file__).read_bytes()),
                          results={fn.__name__: [digest(fn(*inputs(fn), w)) for w in WIDTHS]
                                   for fn in DEVELOP + HELD + CONTROLS}), indent=2))
