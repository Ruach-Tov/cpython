"""Private producer descriptors. Tuple concatenation composes without rendering."""
import _string
import math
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

FORMAT_DECIMAL, FORMAT_STRING, FORMAT_FLOAT = range(7, 10)


def _lower(kind, spec):
    """Return a guarded opcode and parameter without formatting any value."""
    if type(spec) is str:
        if kind is int:
            width = spec.removesuffix('d')
            if not width:
                return FORMAT_DECIMAL, 0
            if (len(width) <= 3 and width.startswith('0') and
                    width.isascii() and width.isdecimal() and int(width) <= 64):
                return FORMAT_DECIMAL, int(width)
        elif kind is str:
            width = spec.removesuffix('s')
            if not width:
                return FORMAT_STRING, 0
            right = width.startswith('>')
            if width.startswith(('<', '>')):
                width = width[1:]
            if (1 <= len(width) <= 2 and not width.startswith('0') and
                    width.isascii() and width.isdecimal() and int(width) <= 64):
                return FORMAT_STRING, int(width) if right else -int(width)
        elif kind is float:
            if not spec:
                return FORMAT_FLOAT, -1
            if spec == 'f':
                return FORMAT_FLOAT, 6
            if spec.startswith('.') and spec.endswith('f'):
                digits = spec[1:-1]
                if (1 <= len(digits) <= 2 and digits.isascii() and
                        digits.isdecimal() and int(digits) <= 17):
                    return FORMAT_FLOAT, int(digits)
    return None


def field(obj, spec='', conversion=None):
    """Bind one already-evaluated field. Never defer a Python callback."""
    if conversion is not None:
        obj = {'s': str, 'r': repr, 'a': ascii}[conversion](obj)
    kind = type(obj)
    lowered = _lower(kind, spec)
    if lowered is not None:
        op, param = lowered
        if not ((kind is int and obj.bit_length() > 64) or
                (kind is float and param == -1 and not math.isfinite(obj))):
            return ((op, (obj, param)),)
    # Normalize str subclasses without invoking an overridden __str__.
    return text(str.__str__(format(obj, spec)))


def template(fmt, /, *args, **kwargs):
    """Lower simple str.format templates. Decide fallback before any callback."""
    def original():
        return text(str.__str__(fmt.format(*args, **kwargs)))

    if type(fmt) is not str or any(type(k) is not str for k in kwargs):
        return original()
    try:
        parts = list(_string.formatter_parser(fmt))
    except ValueError:
        return original()
    auto = manual = False
    index = 0
    bound = []
    for literal, name, spec, conversion in parts:
        if literal:
            bound.append((literal, None, None))
        if name is None:
            continue
        if '{' in spec or '}' in spec or conversion not in (None, 's', 'r', 'a'):
            return original()
        if not name:
            if manual or index >= len(args):
                return original()
            auto = True
            obj = args[index]
            index += 1
        elif name.isascii() and name.isdecimal() and len(name) <= 9:
            if auto or int(name) >= len(args):
                return original()
            manual = True
            obj = args[int(name)]
        elif name.isidentifier() and name in kwargs:
            obj = kwargs[name]
        else:
            return original()

        bound.append((obj, spec, conversion))
    plan = []
    for obj, spec, conversion in bound:
        plan.extend(text(obj) if spec is None else field(obj, spec, conversion))
    return tuple(plan)


def eager(program, utf8=False):
    def part(op, arg):
        if op == TEXT:
            return arg
        if op == FORMAT_DECIMAL:
            x, width = arg
            return format(x, f'0{width}d')
        if op == FORMAT_STRING:
            x, width = arg
            return x.rjust(width) if width > 0 else x.ljust(-width)
        if op == FORMAT_FLOAT:
            x, places = arg
            return format(x, '' if places == -1 else f'.{places}f')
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
