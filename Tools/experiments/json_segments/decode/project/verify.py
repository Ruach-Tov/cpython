"""Compare projected decoding against filtering fully decoded documents."""
import json
import random
import sys
from pathlib import Path
import _json
from projection import compile_projection

assert Path(_json.__file__).resolve() == Path(sys.argv[1]).resolve()/'_json.so'
count = 0


def check(text, fields=('a', '猫'), **options):
    global count
    decode = compile_projection(fields, **options)

    def select(obj):
        if isinstance(obj, dict):
            return {k: v for k, v in obj.items() if k in fields}
        return obj

    def reference(text):
        obj = json.loads(text, **options)
        return list(map(select, obj)) if isinstance(obj, list) else select(obj)

    def outcome(fn):
        try:
            return repr(fn(text))
        except (ValueError, RecursionError) as exc:
            return type(exc), str(exc), getattr(exc, 'pos', None)

    expected = outcome(reference)
    actual = outcome(decode)
    assert actual == expected, (text[:100], expected, actual)
    count += 1


for fields in ((), ('a',), ('a', 'a', '猫'), ('', 'b')):
    for text in ('{}', '[]', '1', 'null', '[true,"x",3]', '  {"a":{"b":2},"c":1}',
                 '[{"a":1,"b":2,"\\u0061":3},[{"b":4}],{"猫":[{"b":5}]}]',
                 '{"a":1,"":-0.0,"b":1e999}', '{"b":true} extra'):
        check(text, fields)

for token in ['-', '+1', '01', '1.', '1e+', '1e-5', '1e99999', '-0', 'NaN',
              'Infinity', '-Infinity', 'null', 'false', 'true', 'tru', '"a\x00b"',
              r'"\uD800"', r'"\q"', r'"\u000z"', '[1,]', '{"a":1,}', '{:1}',
              '9'*5000, '['*100+'123'+']'*100]:
    for strict in (True, False):
        check('[{"a":1, "drop":'+token+'}]', strict=strict)

old = sys.get_int_max_str_digits()
try:
    sys.set_int_max_str_digits(640)
    for n in [19, 20, 639, 640, 641, 1000]:
        check('{"drop":'+'7'*n+'}')
finally:
    sys.set_int_max_str_digits(old)

rng = random.Random(502)
pool = [None, True, False, 0, -1, 123456, 1.25, 10**33, 'a\\b', 'x\ny',
        '猫', '🐈', '\ud800', {'a': [1, {'c': 2}]}, ['foo', 123, None]]
for i in range(150):
    rows = [{k: rng.choice(pool) for k in ('a', 'b', '猫', '', 'c', 'd')}
            for _ in range(8)]
    text = json.dumps(rows, ensure_ascii=bool(i % 2))
    check(text)
    for _ in range(12):
        j = rng.randrange(len(text))
        check(text[:j])
        check(text[:j]+rng.choice('0"\\{}[],:\n\0x')+text[j+1:])

for c in map(chr, range(256)):
    check('{"skip":"a\\' + c + 'b","a":2}')
    check('{"skip":"\\u0' + c + '00","a":2}')
for ch in ['猫', '🐈', '０', 'Ａ', 'é']:
    check('{"skip":"\\u0' + ch + '00","a":2}')
for text in [r'{"skip":"\uD800\uDC00","a":7}', r'{"skip":"\ud800\u0Z00"}',
             r'{"skip":"\u1234\"\\\/\b\f\n\r\t","a":7}']:
    for j in range(len(text)+1):
        check(text[:j])

seen = []
def record(x):
    seen.append(x)
    return x


fn = compile_projection(['a'], parse_int=record, parse_float=record, parse_constant=record)
assert fn('{"b":[123,1.2,NaN],"a":5}') == {'a': '5'}
assert seen == ['123', '1.2', 'NaN', '5']
for hook in ('object_hook', 'object_pairs_hook', 'array_hook'):
    try:
        compile_projection(['a'], **{hook: record})('[{}]')
    except TypeError:
        pass
    else:
        raise AssertionError(hook)
print(count, 'matched')
