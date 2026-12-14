"""Compare unchanged source, verify import guards and stress action caching."""
import importlib
import json
from pathlib import Path
import random
import sys
import tempfile
from types import SimpleNamespace
import _json

import infer_json as compiler
from projection import compile_projection
from reduction import compile_sum_products

assert Path(_json.__file__).resolve() == Path(sys.argv[1]).resolve()/'_json.so'
source = Path('app.py').read_text() + '''
def calculated(data):
    return [r['quantity'] - r['price'] for r in json.loads(data)]

def dynamic(data):
    return [r[next(iter(r))] for r in json.loads(data)]

def aliases(data):
    records = json.loads(data)
    return [(r, r['price']) for r in records]

def options(data):
    return [r['price'] for r in json.loads(data, parse_int=str)]

def escapes(data):
    rows = json.loads(data)
    saved.append(rows)
    return [r["price"] for r in rows]

def altered(data):
    return [r["price"] for r in json.loads(data) if r["quantity"]]

def shadow(sum):
    return [r['price'] for r in json.loads(sum)]
'''
base = {}
exec(source, base)
rows = [{'price': i, 'quantity': 2, 'extra': {'price': -1}} for i in range(80)]
doc = json.dumps(rows)
count = 0


def outcome(fn, text):
    try:
        return repr(fn(text))
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        return type(exc), str(exc), getattr(exc, 'pos', None)


with tempfile.TemporaryDirectory() as directory:
    path = Path(directory)/'ordinary_records.py'
    path.write_text(source)
    sys.path.insert(0, directory)
    finder = compiler.enable(directory)
    try:
        import ordinary_records as app
        assert compiler.stats == {'compiled': 1, 'cached': 0}
        assert 'weavejson2co' in app.__spec__.cached
        importlib.reload(app)
        assert compiler.stats['cached'] == 1
        for name in ('whole', 'dynamic', 'aliases', 'options', 'escapes', 'altered', 'shadow'):
            assert compiler._RUNTIME not in getattr(app, name).__code__.co_names
        for name in ('total', 'pairs', 'prices', 'calculated'):
            assert compiler._RUNTIME in getattr(app, name).__code__.co_names
            for text in [doc, '  '+doc, doc.encode(), doc[:-1], doc+'x', '{}', '[]',
                         json.dumps(rows+[{}]), json.dumps(rows+[{}])+'x',
                         json.dumps(rows+[{'price': 1.5, 'quantity': 2}]),
                         json.dumps(rows+[{'price': 2**90, 'quantity': 2}]),
                         json.dumps(rows+[{'price': {'name': 1}, 'quantity': 2}])]:
                assert outcome(getattr(app, name), text) == outcome(base[name], text)
                count += 1
        assert compiler.bind_sum.cache_info().hits and compiler.bind_projection.cache_info().hits
        app.sum = lambda values: 'rebound'
        assert app.total(doc) == 'rebound'
        del app.sum
        app.json = SimpleNamespace(loads=lambda text: rows[:1])
        assert app.pairs(doc) == [(0, 2)]
        app.json = json
        original = json.loads
        json.loads = lambda text: rows[:2]
        try:
            assert app.total(doc) == 2
        finally:
            json.loads = original
        path.write_text(source.replace("row['price']", "row['quantity']"))
        importlib.reload(app)
        assert compiler.stats['compiled'] == 2 and app.total(doc) == 320
    finally:
        sys.meta_path.remove(finder)
        sys.path.remove(directory)

# The keys have identical length and ends, saturating the sampled hash bucket.
rng = random.Random(275)
keys = [f'aa{i:03d}zz' for i in range(80)]
for i in range(100):
    left, right = rng.sample(keys, 2)
    rows = []
    for j in range(12):
        row = dict.fromkeys(rng.sample(keys, 80), j)
        row[left] = j + 2
        row[right] = 3*j
        row['nested'] = {left: [1, 2], right: 9, 'extra': 7}
        rows.append(row)
    text = json.dumps(rows)
    if i % 2:
        text = text.replace('aa', r'\u0061a')
    for fields in [(left, right), (right,), ('nested',), (), tuple(keys)]:
        assert compile_projection(fields)(text) == [
            {k: v for k, v in row.items() if k in fields} for row in rows]
        count += 1
    assert compile_sum_products(left, right)(text) == sum(r[left]*r[right] for r in rows)
    count += 1
print(count, 'compiler and selection comparisons passed')
