"""Compare with the full decode and Python generator, including exceptions."""
import json
from pathlib import Path
import random
import sys
import _json
from reduction import compile_sum_products, _compile_scan

assert Path(_json.__file__).resolve() == Path(sys.argv[1]).resolve()/'_json.so'
count = 0


def check(text, left='a', right='b', *, native=None):
    global count
    reduce = compile_sum_products(left, right)

    def reference(t):
        return sum(row[left] * row[right] for row in json.loads(t))

    def outcome(fn):
        try:
            result = fn(text)
            return type(result), repr(result)
        except (TypeError, KeyError, ValueError, OverflowError, RecursionError) as exc:
            return type(exc), str(exc), getattr(exc, 'pos', None)

    expected = outcome(reference)
    actual = outcome(reduce)
    assert expected == actual, (text[:120], expected, actual)
    if native is not None:
        try:
            value = _compile_scan(left, right)(text)
        except NotImplementedError:
            value = NotImplemented
        assert (value is not NotImplemented) == native, text[:120]
    count += 1


for doc in ['[]', ' [{"a":2,"b":-3,"a":5}] ',
            r'[{"a":-7,"b":-0,"\u0061":4}]',
            '[{"x":[{"a":100,"b":300}],"a":3,"b":4}]',
            '[{"a":9223372036854775807,"b":1}]',
            '[{"a":-4611686018427387904,"b":2}]']:
    check(doc, native=True)
check('[{"a":-11}]', 'a', 'a', native=True)
check('[{"猫":3,"":7}]', '猫', '', native=True)
for doc in ['[{}]', '[1]', '{}', 'null', '[[]]', '[{"a":1,"b":false}]',
            '[{"a":1.5,"b":3}]', '[{"a":1,"b":NaN}]',
            '[{"a":{"x":3},"b":1}]', '[{"a":[1],"b":1}]',
            '[{"a":null,"b":2,"a":3}]',
            '[{"a":9223372036854775807,"b":2}]',
            '[{"a":-9223372036854775808,"b":1}]',
            '[{"a":18446744073709551616,"b":1}]',
            '[{"a":9223372036854775807,"b":1},{"a":1,"b":1}]',
            '[{"a":-4611686018427387904,"b":2},{"a":1,"b":-1}]']:
    check(doc, native=False)
for doc in ['[{},1e]', '[{"a":null,"b":1}] extra', '[{"a":1,"b":2,"x":"\\q"}]',
            '[{"a":2,"b":3,"x":'+'9'*5000+'}]', '\ufeff[]', b'[]', bytearray(b'[]')]:
    check(doc)

rng = random.Random(50)
for i in range(300):
    rows = [dict(a=rng.randrange(-10**7, 10**7), b=rng.randrange(-100, 100),
                 ignored=[{"a":1}, "x\\y\n", 1.5, False]) for _ in range(i % 17 + 1)]
    text = json.dumps(rows)
    check(text, native=True)
    for j in range(6):
        k = rng.randrange(len(text))
        check(text[:k])
        check(text[:k] + rng.choice('0.,"\\:[]{}x') + text[k+1:])
    rows[-1]['a'] = rng.choice([None, True, {}, [], 1e300, 1 << 100, 2.5])
    check(json.dumps(rows), native=False)

print(count, 'matched')
