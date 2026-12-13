"""Reusable, private Weave formatting plans for GIL CPython."""
import _string

from _common import _bind_plan
from common import FORMAT_FLOAT, TEXT, _lower

_AUTO = FORMAT_FLOAT + 1


def _instructions(fmt):
    auto = manual = False
    index = 0
    code = []
    for literal, name, spec, conversion in _string.formatter_parser(fmt):
        if literal:
            code.append((TEXT, literal, 0))
        if name is None:
            continue
        if conversion is not None:
            return None
        if not name:
            if manual:
                return None
            auto = True
            key = index
            index += 1
        elif name.isascii() and name.isdecimal() and len(name) <= 9:
            if auto:
                return None
            manual = True
            key = int(name)
        elif name.isidentifier():
            key = name
        else:
            return None

        if not spec:
            # The empty spec is polymorphic. Cache the last exact type in C.
            code.append((_AUTO, key, 0))
        else:
            lowered = _lower(int, spec) or _lower(str, spec) or _lower(float, spec)
            if lowered is None:
                return None
            op, param = lowered
            code.append((op, key, param))
    return tuple(code)


def compile(fmt, /):
    """Retain a template, never its arguments. Format errors occur at render."""
    if type(fmt) is not str:
        raise TypeError('weave.compile requires an exact str')
    try:
        code = _instructions(fmt)
    except ValueError:
        code = None
    return _bind_plan(fmt, code)
