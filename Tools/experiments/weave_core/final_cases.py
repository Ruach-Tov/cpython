"""Final-state suite. Pin source and outputs before implementing the planner."""
import hashlib
import json
import sys
from pathlib import Path


def fibonacci(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def pell(n):
    p, q = 0, 1
    for _ in range(n):
        p, q = q, p + 2*q
    return p


def displacement(n):
    position, velocity = 7, -3
    for _ in range(n):
        velocity += 2
        position += velocity
    return position


def rotation(n):
    x, y = 4, 9
    for _ in range(n):
        x, y = -y, x
    return x - y


def inventory(n):
    stock = 100
    for _ in range(n):
        stock += 7
    return stock


def tribonacci(n):
    a, b, c = 0, 0, 1
    for _ in range(n):
        a, b, c = b, c, a + b + c
    return a


def rounded(n):
    x = 19
    for _ in range(n):
        x = round(x * 0.5)
    return x


def history(n):
    a, b = 0, 1
    out = []
    for _ in range(n):
        a, b = b, a + b
        out.append(a)
    return out


kernels = fibonacci, pell, displacement, rotation, inventory, tribonacci
sizes = -1, 0, 1, 8, 64, 512, 4096, 32768, 131072


def manifest():
    result = dict(source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    for fn in kernels:
        result[fn.__name__] = [
            hashlib.sha256(hex(fn(n)).encode()).hexdigest() for n in sizes]
    return json.dumps(result, indent=2) + '\n'


if __name__ == '__main__':
    if sys.argv[1:] == ['--print']:
        print(manifest(), end='')
    else:
        assert manifest() == Path(__file__).with_suffix('.json').read_text()
