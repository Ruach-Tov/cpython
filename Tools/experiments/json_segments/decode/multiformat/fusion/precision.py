"""Slow, exact fallback and coefficient compiler for IEEE round-to-nearest-even."""
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import math
import re

# Use ASCII punctuation with Python's Unicode decimal digits and underscores.
decimal = re.compile(r'[+-]?(?:\d(?:_?\d)*(?:\.(?:\d(?:_?\d)*)?)?|\.\d(?:_?\d)*)(?:[eE][+-]?\d(?:_?\d)*)?')


class RealToken(str):
    """Retain JSON decimal tokens until the consumer chooses precision."""


def integer(v):
    return int(float(v)) if isinstance(v, RealToken) else int(v)


def rounded(value, item):
    """Round an exact rational to a representable multiple of 2**shift."""
    if not value:
        return 0.0
    precision, minimum, maximum = (24, -126, 127) if item == 4 else (53, -1022, 1023)
    n, d = abs(value.numerator), value.denominator
    exponent = n.bit_length() - d.bit_length()
    if n << max(-exponent, 0) < d << max(exponent, 0):
        exponent -= 1
    shift = max(exponent, minimum) - precision + 1
    n <<= max(-shift, 0)
    d <<= max(shift, 0)
    q, r = divmod(n, d)
    if 2*r > d or (2*r == d and q & 1):
        q += 1
    overflow = exponent > maximum or (exponent == maximum and q >= 1 << precision)
    result = math.inf if overflow else math.ldexp(q, shift)
    return -result if value < 0 else result


def convert(value, item):
    if isinstance(value, str):
        text = value.strip()
        if not decimal.fullmatch(text):
            # Python validates special values and raises for invalid syntax.
            return float(value)
        try:
            d = Decimal(text)
        except InvalidOperation:
            # Exponents outside Decimal's range are well beyond binary64.
            return float(text)
        if not d or d.adjusted() < -330:
            return -0.0 if d.is_signed() else 0.0
        if d.adjusted() > 310:
            return -math.inf if d.is_signed() else math.inf
        value = d
    if isinstance(value, float) and (not value or not math.isfinite(value)):
        return value
    return rounded(Fraction(value), item)


def fused(x, pair, item):
    if pair is None:
        return x
    a, b = pair
    # Constants are finite. Handle signed zeros and infinities explicitly.
    if not math.isfinite(x) or not x or not a:
        return x*a + b
    return rounded(Fraction(x)*Fraction(a) + Fraction(b), item)


def parameters(names, affine, item):
    mapping = {} if affine is None else dict(affine)
    if mapping.keys() - set(names):
        raise ValueError('unknown output column')
    result = []
    for name in names:
        if name not in mapping:
            result.append(None)
            continue
        pair = mapping[name]
        if type(pair) not in (tuple, list) or len(pair) != 2:
            raise ValueError('expected (scale, bias)')
        values = tuple(convert(v, item) for v in pair)
        if not all(map(math.isfinite, values)):
            raise ValueError('expected finite coefficients in destination precision')
        result.append(values)
    return tuple(result)
