"""Run with system python3 -I, outside the experimental import path."""
import json
import random
import sys

assert 'pipeline' not in sys.modules and '_unified' not in sys.modules
rng = random.Random(3811)
texts = ['abc', 'a"b', '/', '\\', '🍎', '\x00\n', '\x7f', '\ud800', 'é', '']
numbers = [0, -1, 3, 2**62, 2**80, -2**63, 1.25, None, False, '9', []]


def docs():
    for i in range(3000):
        rows = []
        for _ in range(rng.randrange(1, 7)):
            row = dict(active=rng.choice([True, False, 0, 1]),
                       name=rng.choice(texts), qty=rng.randint(-3, 3),
                       price=rng.randrange(-1000, 1000), extra=[{}, 'x'])
            if i % 3 == 0:
                row['price'] = rng.choice(numbers)
                row['active'] = rng.choice([{}, 1, 'yes', False, None, []])
            if i % 7 == 0:
                del row[rng.choice(list(row))]
            keys = list(row)
            rng.shuffle(keys)
            rows.append({k: row[k] for k in keys})
        yield json.dumps(rows, ensure_ascii=bool(i % 2))


for doc in docs():
    try:
        result = json.dumps([dict(name=r['name'], total=r['price'] * r['qty'])
                             for r in json.loads(doc) if r['active']])
        outcome = ['ok', result]
    except Exception as exc:
        outcome = [type(exc).__name__, str(exc)]
    print(json.dumps([doc, outcome]))
