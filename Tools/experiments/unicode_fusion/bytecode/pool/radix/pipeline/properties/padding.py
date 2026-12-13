"""Compile the string-only subset [[fill]align][width]s.

Use {} for the runtime width operand. No arbitrary format expressions.
"""
from typing import NamedTuple
import sys
from _properties import excludes


class Pad(NamedTuple):
    align: str
    fill: str
    width: int | None

    def bind(self, width=None):
        if self.width is not None:
            if width is not None:
                raise ValueError("width already bound")
            return self
        if type(width) is not int or not 0 <= width <= sys.maxsize:
            raise ValueError("expected a nonnegative width")
        return Pad(self.align, self.fill, width)

    def excludes(self, forbidden, values, sep='', width=None):
        """Prove absence in sep.join(format(v, spec) for v in values)."""
        plan = self.bind(width)
        return excludes(forbidden, sep, values, (), plan.width, plan.fill, True)

    def excludes_after_str(self, forbidden, values, sep='', width=None):
        """Like excludes, but str(v) explicitly precedes each padding operation."""
        plan = self.bind(width)
        return excludes(forbidden, sep, values, (), plan.width, plan.fill, False)

    def renderer(self, fallback=None):
        """Lower a static or dynamic width to a guarded (width, value) call."""
        align, fill, fixed = self
        justify = {'>': str.rjust, '<': str.ljust}.get(align)
        def render(width, value):
            if fixed is not None:
                if width is not None:
                    raise ValueError("width already bound")
                width = fixed
            if type(width) is not int or not 0 <= width <= sys.maxsize or type(value) is not str:
                if fallback is not None:
                    return fallback(width, value)
                raise TypeError("unsupported padding operands")
            if justify is not None:
                return justify(value, width, fill)
            # str.center can put an odd extra space on the other side.
            extra = width - len(value)
            if extra <= 0:
                return value
            return fill * (extra // 2) + value + fill * (extra - extra // 2)
        return render


def compile_pad(spec):
    if type(spec) is not str or not spec.endswith('s'):
        raise ValueError('expected a string specification')
    body = spec[:-1]
    if len(body) >= 2 and body[1] in '<>^':
        fill, body = body[0], body[1:]
    else:
        fill = ' '
    if not body or body[0] not in '<>^':
        raise ValueError('explicit alignment required')
    align, digits = body[0], body[1:]
    if digits == '{}':
        width = None
    elif digits.isascii() and digits.isdecimal() and digits[0] != '0':
        width = int(digits)
        if width > sys.maxsize:
            raise ValueError('width out of range')
    elif not digits:
        width = 0
    else:
        raise ValueError('unsupported width')
    return Pad(align, fill, width)


def install(module):
    for name, direction in (('_padleft', '>'), ('_padright', '<'), ('_padboth', '^')):
        program = compile_pad(direction + '{}s')
        setattr(module, name, program.renderer(getattr(module, name)))
