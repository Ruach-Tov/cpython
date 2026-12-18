"""Freeze whole output fingerprints with the unmodified interpreter."""


def totals(xs, w):
    return [sum(xs[i-w:i]) for i in range(w, len(xs)+1)]


def lowpass(xs, w):
    return [sum(xs[i-w:i])/w for i in range(w, len(xs)+1)]


def forward(samples, width):
    return [sum(samples[k:k+width]) for k in range(len(samples)-width+1)]


def quantized(data, size):
    return [sum(data[i-size:i])//size for i in range(size, len(data)+1)]


def forward_mean(signal, taps):
    return [sum(signal[t:t+taps])/taps for t in range(len(signal)-taps+1)]


def history(data, length):
    out = []
    for stop in range(length, len(data)):
        out.append(sum(data[stop-length:stop]))
    return out


def stride(xs, w):
    return [sum(xs[i-w:i:2]) for i in range(w, len(xs)+1)]


def partial(xs, w):
    return [sum(xs[i-w:i]) for i in range(len(xs))]


def rounded(xs, w):
    return [sum(xs[i-w:i])/w for i in range(w, len(xs)+1)]


DEVELOP = (totals, lowpass, forward)
HELD = (quantized, forward_mean, history)
CONTROLS = (stride, partial, rounded)
WIDTHS = (1, 4, 16, 64, 256, 1024, 4096, 8192)
N = 8192


def inputs(fn, n=N):
    if fn is rounded:
        return [1e16, 1., -1e16, 0.125] * (n//4)
    return [((k*103 + k*k*17) % 65536) - 32768 for k in range(n)]


def digest(values):
    from hashlib import sha256
    return sha256(repr(values).encode()).hexdigest()


if __name__ == '__main__':
    from pathlib import Path
    import json
    print(json.dumps(dict(source=digest(Path(__file__).read_bytes()),
                          results={f.__name__: [digest(f(inputs(f), w)) for w in WIDTHS]
                                   for f in DEVELOP + HELD + CONTROLS}), indent=2))
