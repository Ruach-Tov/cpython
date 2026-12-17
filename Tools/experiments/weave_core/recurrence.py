"""Opt-in scalar affine scans with exact, half-even fixed-point state."""
from fractions import Fraction
from math import lcm

from progressive import numeric_plan

try:
    import _affine_scan
except ModuleNotFoundError as exc:
    if exc.name != '_affine_scan':
        raise
    _affine_scan = None


def number(text):
    if type(text) is not str or not (token := numeric_plan.decimal_token(text)):
        raise ValueError('expected a finite decimal string')
    return numeric_plan.fraction(token)


def bind(expression, state, parameters, *, places=2):
    """Lower a Weave expression to (a * ticks + b) / d or decline with None."""
    if type(places) is not int or not 0 <= places <= 18:
        raise ValueError('expected 0..18 decimal places')
    if type(state) is not str or type(parameters) is not dict or state in parameters:
        raise ValueError('separate the state from constant parameters')
    code = numeric_plan.compile_numeric(expression, policy='exact').code
    stack = []
    seen = False
    for op, name in code:
        if op == 'FLOAT':
            if name == state:
                seen = True
                stack.append((1, 0))
            else:
                stack.append((0, number(parameters[name])))
            continue
        c, d = stack.pop()
        a, b = stack.pop()
        if op == 'ADD':
            pair = a + c, b + d
        elif op == 'SUB':
            pair = a - c, b - d
        elif op == 'MUL' and not (a and c):
            pair = a*d + b*c, b*d
        elif op == 'DIV' and not c and d:
            pair = Fraction(a, d), Fraction(b, d)
        else:
            return None
        if any(max(v.numerator.bit_length(), v.denominator.bit_length()) > 32768
               for v in pair):
            return None
        stack.append(pair)
    if not seen:
        return None
    a, b = stack.pop()
    b *= 10**places
    d = lcm(a.denominator, b.denominator)
    return Scan(int(a*d), int(b*d), d, places)


def fixed(ticks, places):
    digits = str(abs(ticks)).zfill(places + 1)
    if places:
        digits = digits[:-places] + '.' + digits[-places:]
    return ('-' if ticks < 0 else '') + digits


class Scan:
    def __init__(self, a, b, d, places):
        self.coefficients = a, b, d
        self.places = places

    def ticks(self, text):
        value = number(text) * 10**self.places
        if value.denominator != 1:
            raise ValueError('initial value must be on the fixed-point grid')
        return int(value)

    def states(self, start, count):
        """Yield successive rounded integer states with arbitrary precision."""
        if type(start) is not int or type(count) is not int or count < 0:
            raise ValueError('expected integer ticks and nonnegative step count')
        a, b, d = self.coefficients
        for _ in range(count):
            q, r = divmod(a*start + b, d)
            start = q + (r > d-r or (r == d-r and q % 2))
            yield start

    def render(self, start, count, columns, *, last=None, index_width=1,
               native=True):
        """Each column is (width, prior weight, current weight, constant ticks)."""
        if last is None:
            last = columns
        if (type(start) is not int or type(count) is not int or count < 0
                or type(index_width) is not int or not 1 <= index_width <= 128):
            raise ValueError('invalid scan arguments')
        for layout in (columns, last):
            if (type(layout) is not tuple or not 1 <= len(layout) <= 32
                    or any(type(c) is not tuple or len(c) != 4
                           or any(type(i) is not int for i in c)
                           or not 1 <= c[0] <= 128 for c in layout)):
                raise ValueError('invalid column layout')
        if native and _affine_scan is not None:
            try:
                return _affine_scan.render(*self.coefficients, self.places,
                                           start, count, index_width, columns, last)
            except OverflowError:
                # Pure private computation. No output has escaped.
                pass
        lines = []
        for i, end in enumerate(self.states(start, count), 1):
            parts = [str(i).rjust(index_width)]
            for width, a, b, c in (last if i == count else columns):
                parts.append(fixed(a*start + b*end + c, self.places).rjust(width))
            lines.append(' '.join(parts))
            start = end
        return '\n'.join(lines)
