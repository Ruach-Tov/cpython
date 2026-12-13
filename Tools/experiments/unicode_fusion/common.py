"""Private producer descriptors. Tuple concatenation composes without rendering."""
import json
from _common import compose
from adaptive import reference

TEXT, SLICES, TABLE, JSON_VALUE = range(4)

def text(s):
    return ((TEXT, s),)

def slices(words):
    return ((SLICES, words),)

def table(rows):
    return ((TABLE, rows),)

def value(obj):
    return ((JSON_VALUE, obj),)

def eager(program, utf8=False):
    def part(op, arg):
        if op == TEXT:
            return arg
        if op == JSON_VALUE:
            return json.dumps(arg, ensure_ascii=False)
        if op not in (SLICES, TABLE):
            raise ValueError('invalid opcode')
        return reference(arg, op == TABLE)
    result = ''.join(part(*item) for item in program)
    return result.encode() if utf8 else result

def render(program, utf8=False):
    result = compose(program, utf8)
    return eager(program, utf8) if result is None else result
