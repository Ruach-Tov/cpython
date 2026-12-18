"""Restricted numeric Weave programs. No Python source evaluation or global hooks."""
from array import array
if __package__ == "_weave_core":
    from .field_demand import KEEP_TEXT, READ_VALUE, Demand
else:
    from field_demand import KEEP_TEXT, READ_VALUE, Demand
import ast
import csv
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
import io
import json
import math
import operator
import re
import sys

try:
    if __package__:
        from importlib import import_module
        _weave_decimal = import_module("._weave_decimal", __package__)
    else:
        import _weave_decimal
except ModuleNotFoundError as exc:
    if exc.name != (__package__ + "." if __package__ else "") + "_weave_decimal":
        raise
    _weave_decimal = None

# Match native_decimal.c. Each word is one opcode and one operand byte.
NATIVE_OPS = ('FLOAT', 'ADD', 'SUB', 'MUL', 'DIV')
NATIVE_SINKS = {'str': 0, 'json': 0, 'csv': 1, 'float32': 2, 'float64': 3, 'rational': 4}


def lower(code, policy, destination):
    if _weave_decimal is None or not (policy == 'exact' or
            (policy == 'preserve' and len(code) == 1 and destination == 'float32')):
        return None
    slots = {}
    words = bytearray()
    for op, key in code:
        arg = slots.setdefault(key, len(slots)) if op == 'FLOAT' else 0
        words.extend((NATIVE_OPS.index(op), arg))
    return bytes(words), tuple(slots), NATIVE_SINKS[destination]


POLICIES = ('python', 'preserve', 'exact', 'diagnose')
SINKS = ('str', 'csv', 'json', 'float32', 'float64', 'rational')
OPS = {ast.Add: 'ADD', ast.Sub: 'SUB', ast.Mult: 'MUL', ast.Div: 'DIV'}
APPLY = dict(ADD=operator.add, SUB=operator.sub, MUL=operator.mul, DIV=operator.truediv)
# Python decimal grammar on exact strings. Non-decimal forms go to float().
DIGITS = r'\d(?:_?\d)*'
FINITE = re.compile(rf'[+-]?(?:{DIGITS}(?:\.(?:{DIGITS})?)?|\.{DIGITS})(?:[Ee][+-]?{DIGITS})?')
JSON_FLOAT = re.compile(r'-?(?:0|[1-9][0-9]*)(?:\.[0-9]+(?:[eE][+-]?[0-9]+)?|[eE][+-]?[0-9]+)')
SPACE = ' \t\r\n\v\f'


def decimal_token(text):
    # float accepts non-ASCII decimal digits and Unicode whitespace but
    # rejects ASCII record separators even though str.strip accepts them.
    s = text.strip(SPACE) if text.isascii() else ''.join(
        ' ' if ord(c) >= 128 and c.isspace() else c for c in text).strip(SPACE)
    return s if FINITE.fullmatch(s) else None


def transport(text, token, sink):
    if sink != 'json':
        return text
    if JSON_FLOAT.fullmatch(token):
        return token
    # Normalize Python-only spellings without expanding exponents or
    # introducing binary64. Keep the downstream token float-shaped.
    import unicodedata
    s = ''.join(str(unicodedata.decimal(c)) if not c.isascii() else c
                for c in token if c != '_').lower()
    sign = '-' if s.startswith('-') else ''
    mantissa, e, exponent = s.lstrip('+-').partition('e')
    whole, dot, part = mantissa.partition('.')
    return sign + (whole.lstrip('0') or '0') + ('.'+part if part else '.0') + e + exponent


def narrow(x):
    return array('f', [x])[0]


def round32(q):
    """One nearest-even rounding in units of the target binade or subnormal."""
    n, d = abs(q.numerator), q.denominator
    exponent = n.bit_length() - d.bit_length()
    if (n << max(-exponent, 0)) < (d << max(exponent, 0)):
        exponent -= 1
    shift = max(-149, exponent - 23)
    if exponent > 127:
        return -math.inf if q < 0 else math.inf
    units, rem = divmod(n << max(0, -shift), d << max(0, shift))
    divisor = d << max(0, shift)
    units += 2*rem > divisor or (2*rem == divisor and units & 1)
    v = math.ldexp(units, shift) if units < 2**24 or exponent < 127 else math.inf
    return -v if q < 0 else v


def decimal_equal(token, v):
    # A nonzero significand in a <=4096-character token cannot equal
    # a finite binary64 with a decimal exponent this large.
    if len(exponent_digits(token)) > 16:
        return v == 0 and not any(int(c) for c in token.lower().partition('e')[0] if c.isdecimal())
    return Decimal(token) == Decimal.from_float(v)


def exponent_digits(token):
    exp = token.lower().partition('e')[2]
    return ''.join(str(int(c)) for c in exp if c.isdecimal()).lstrip('0')


def fraction(token):
    if len(token) > 4096:
        raise OverflowError('Weave exact token budget exceeded')
    digits = exponent_digits(token)
    if len(digits) > 4 or int(digits or '0') > 4096:
        raise OverflowError('Weave exact exponent budget exceeded')
    return Fraction(Decimal(token))


def exact_text(q, sink):
    # A rational has a finite decimal expansion iff its reduced denominator
    # contains only factors of two and five. Never silently approximate.
    d = q.denominator
    twos = (d & -d).bit_length()-1
    d >>= twos
    fives = 0
    while d % 5 == 0:
        fives += 1
        d //= 5
    if d != 1:
        if sink == 'json':
            raise ValueError('no finite JSON decimal for this rational')
        return str(q)
    scale = max(twos, fives)
    coefficient = abs(q.numerator) * 2**(scale-twos) * 5**(scale-fives)
    digits = str(coefficient).zfill(scale+1)
    return ('-' if q < 0 else '') + (digits[:-scale]+'.'+digits[-scale:] if scale else digits+'.0')


def write(value, sink):
    if sink == 'csv':
        out = io.StringIO(newline='')
        csv.writer(out).writerow([value])
        return out.getvalue()
    return value


def python_result(x, sink):
    if sink == 'float32':
        return narrow(x)
    if sink == 'float64':
        return x
    if sink == 'json':
        return json.dumps(x, allow_nan=False)
    return write(str(x), sink)


def exact_result(q, negative, sink):
    if sink == 'rational':
        return q
    if not q and negative:
        return -0.0 if sink.startswith('float') else write('-0.0', sink)
    if sink == 'float32':
        return round32(q)
    if sink == 'float64':
        try:
            return float(q)
        except OverflowError:
            return -math.inf if q < 0 else math.inf
    return write(exact_text(q, sink), sink)


@dataclass(frozen=True)
class Numeric:
    code: tuple
    policy: str
    destination: str
    demand: Demand
    native_spec: tuple | None = None

    def explain(self):
        return '\n'.join([f'Numeric policy  {self.policy}', *(
            f'  {i:02}  {op} {key}'.rstrip() for i,(op,key) in enumerate(self.code)),
            'Engine  '+('native decimal with rational continuation' if self.native_spec else 'Python'),
            'Demand  '+self.demand.name, 'Destination  '+self.destination])

    def __call__(self, row):
        if self.native_spec is not None:
            return _weave_decimal.run(self, row, self.native_spec, False)
        return self.reference(row)

    def probe(self, row):
        """Describe the native prefix only. Use __call__ for full validation."""
        if self.native_spec is None:
            return 'reference', 0, 0
        return _weave_decimal.run(self, row, self.native_spec, True)

    def reference(self, row):
        if type(row) is not dict or any(type(k) is not str for k in row):
            raise TypeError('expected an exact dict with exact str keys')
        policy, sink = self.policy, self.destination
        if policy == 'diagnose':
            result = self._python(row)
            if sink == 'float32':
                try:
                    direct = self._exact(row)
                except (ValueError, OverflowError, ZeroDivisionError):
                    print('weave: exact comparison unavailable', file=sys.stderr)
                else:
                    if direct.hex() != result.hex():
                        print('weave: direct rounding differs at float32', file=sys.stderr)
            return result
        if policy == 'python' or (policy == 'preserve' and len(self.code) != 1):
            return self._python(row)
        if policy == 'preserve':
            text = field(row, self.code[0][1])
            token = decimal_token(text)
            if not token:
                return python_result(float(text), sink)
            if self.demand == KEEP_TEXT:
                return write(transport(text, token, sink), sink)
            if sink == 'float64':
                return float(text)
        return self._exact(row)

    def _python(self, row):
        stack = []
        for i, (op, key) in enumerate(self.code):
            if op == 'FLOAT':
                text = field(row, key)
                v = float(text)
                if self.policy == 'diagnose':
                    token = decimal_token(text)
                    if token and (not math.isfinite(v) or len(token) > 4096):
                        reason = 'binary64 overflow' if not math.isfinite(v) else 'comparison budget exceeded'
                    elif token and not decimal_equal(token, v):
                        reason = 'binary64 rounding'
                    elif str(v) != text:
                        reason = 'spelling changed'
                    else:
                        reason = None
                    if reason:
                        print(f'weave: {i} {key}: {reason}', file=sys.stderr)
            else:
                b, a = stack.pop(), stack.pop()
                v = APPLY[op](a, b)
                if self.policy == 'diagnose' and math.isfinite(a) and math.isfinite(b):
                    if not math.isfinite(v) or APPLY[op](Fraction(a), Fraction(b)) != Fraction(v):
                        print(f'weave: {i} {op}: binary64 arithmetic rounding', file=sys.stderr)
            stack.append(v)
        return python_result(stack[0], self.destination)

    def _resume(self, row, pc, live):
        if self.policy == 'preserve' and pc == 0:
            return self.reference(row)  # Includes NaN/infinity spellings.
        stack = [(Fraction(c * 10**max(e, 0), 10**max(-e, 0)), bool(negative))
                 for c, e, negative in live]
        return self._exact(row, pc, stack)

    def _exact(self, row, pc=0, stack=None):
        # A separate sign bit retains negative zero through exact arithmetic.
        if stack is None:
            stack = []
        for op, key in self.code[pc:]:
            if op == 'FLOAT':
                text = field(row, key)
                token = decimal_token(text)
                if not token:
                    float(text)  # Preserve Python's syntax error.
                    raise ValueError('exact mode requires finite decimal input')
                q, negative = fraction(token), token.startswith('-')
            else:
                (b, sb), (a, sa) = stack.pop(), stack.pop()
                q = APPLY[op](a, b)
                if max(q.numerator.bit_length(), q.denominator.bit_length()) > 32768:
                    raise OverflowError('Weave rational budget exceeded')
                if q:
                    negative = q < 0
                elif op in ('MUL', 'DIV'):
                    negative = sa != sb
                else:
                    negative = not a and not b and sa and (sb if op == 'ADD' else not sb)
            stack.append((q, negative))
        return exact_result(*stack[0], self.destination)

    def batch(self, rows):
        if self.destination not in ('float32', 'float64'):
            raise ValueError('batch requires a binary destination')
        return memoryview(array('f' if self.destination == 'float32' else 'd',
                                (self(row) for row in rows)))


def field(row, key):
    value = row[key]
    if type(value) is not str:
        raise TypeError('numeric inputs must be exact strings')
    return value


def compile_numeric(expression, *, destination='str', policy=None):
    if policy is None:
        policy = sys._xoptions.get('weave-numeric', 'python')
    if policy not in POLICIES or destination not in SINKS:
        raise ValueError('unknown Weave numeric policy or destination')
    if destination == 'rational' and policy != 'exact':
        raise ValueError('rational destination requires exact mode')
    if type(expression) is not str:
        raise TypeError('expected expression text')
    code = []

    def emit(node):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == 'float' and len(node.args) == 1
                and isinstance(node.args[0], ast.Name) and not node.keywords):
            code.append(('FLOAT', node.args[0].id))
        elif isinstance(node, ast.BinOp) and type(node.op) in OPS:
            emit(node.left)
            emit(node.right)
            code.append((OPS[type(node.op)], ''))
        else:
            raise ValueError('expected float(field) with +, -, * or /')
        if len(code) > 256:
            raise ValueError('too many numeric instructions')

    root = ast.parse(expression, mode='eval').body
    if (destination == 'str' and isinstance(root, ast.Call)
            and isinstance(root.func, ast.Name) and root.func.id == 'str'
            and not root.keywords and len(root.args) == 1):
        root = root.args[0]
    emit(root)
    demand = READ_VALUE
    if policy == 'preserve' and len(code) == 1 and destination in ('str','csv','json'):
        demand = KEEP_TEXT
    elif policy == 'diagnose':
        demand |= Demand.SPELLING
    return Numeric(tuple(code), policy, destination, demand, lower(code, policy, destination))
