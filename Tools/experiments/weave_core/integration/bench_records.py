"""Warm calls only. Run this script with and without -X weave=on."""
import json
from statistics import median
from timeit import repeat


def subtotal(rows):
    n = 0
    for r in rows:
        n += r["quantity"] * r["price"]
    return n


def total(document):
    return sum(row['price'] * row['quantity'] for row in json.loads(document))


for size in (64, 1024, 16384):
    rows = [dict(quantity=i % 31, price=i % 101) for i in range(size)]
    document = json.dumps(rows)
    expected = sum((i % 31) * (i % 101) for i in range(size))
    count = max(8, 100_000 // size)
    for func, data in ((subtotal, rows), (total, document)):
        if func(data) != expected:
            raise AssertionError((size, func))
        seconds = median(repeat(lambda: func(data), number=count, repeat=7))
        print(size, func.__name__, round(seconds * 1e6 / count, 2), 'us')
