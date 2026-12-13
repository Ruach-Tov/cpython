"""Private producer descriptors. Tuple concatenation composes without rendering."""
import html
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

OPEN_JSON, OPEN_HTML, CLOSE = range(4,7)

def quoted(program):
    return ((OPEN_JSON,None),) + program + ((CLOSE,None),)

def escaped_html(program):
    return ((OPEN_HTML,None),) + program + ((CLOSE,None),)

def eager(program, utf8=False):
    def part(op, arg):
        if op == TEXT:
            return arg
        if op == JSON_VALUE:
            return json.dumps(arg, ensure_ascii=False)
        if op not in (SLICES, TABLE):
            raise ValueError('invalid opcode')
        return reference(arg, op == TABLE)
    pieces, stack = [], []
    for op, arg in program:
        if op in (OPEN_JSON, OPEN_HTML):
            stack.append((op, pieces))
            pieces = []
        elif op == CLOSE:
            if not stack:
                raise ValueError('unmatched transform end')
            mode, parent = stack.pop()
            inner = ''.join(pieces)
            pieces = parent
            pieces.append(json.dumps(inner, ensure_ascii=False)
                          if mode == OPEN_JSON else html.escape(inner))
        else:
            pieces.append(part(op, arg))
    if stack:
        raise ValueError('unclosed transform')
    result = ''.join(pieces)
    return result.encode() if utf8 else result

def render(program, utf8=False):
    result = compose(program, utf8)
    return eager(program, utf8) if result is None else result
