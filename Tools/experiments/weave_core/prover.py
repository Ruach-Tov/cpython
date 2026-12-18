"""Abstract interpretation of one validated, unconditional Weave integer result.

Facts describe successful native rows only. Validation is an effect, even
when integer arithmetic and the resulting decimal are constant.
"""
from dataclasses import dataclass, replace

if __package__ == "_weave_core":
    from . import _unified
    from .field_demand import CHECK_ONLY, READ_VALUE
    from .unified import LOAD, ADD, SUB, MUL, SUM, ZERO
    from .transduce import Projection, LITERAL, DECIMAL
else:
    import _unified
    from field_demand import CHECK_ONLY, READ_VALUE
    from unified import LOAD, ADD, SUB, MUL, SUM, ZERO
    from transduce import Projection, LITERAL, DECIMAL

CHECK = 7
I64 = (-2**63, 2**63 - 1)
DIGITS = frozenset('0123456789')


@dataclass(frozen=True, slots=True)
class Text:
    alphabet: frozenset
    length: tuple
    literal: str | None = None

    @classmethod
    def constant(cls, s):
        return cls(frozenset(s), (len(s), len(s)), s)

    @property
    def width(self):
        largest = max(map(ord, self.alphabet), default=0)
        return 1 if largest <= 255 else 2 if largest <= 65535 else 4

    def excludes(self, chars):
        return self.alphabet.isdisjoint(chars)

    def __add__(self, other):
        if self.literal is not None and other.literal is not None:
            return Text.constant(self.literal + other.literal)
        return Text(self.alphabet | other.alphabet,
                    tuple(x+y for x, y in zip(self.length, other.length)))


@dataclass(frozen=True, slots=True)
class Integer:
    bounds: tuple
    key: tuple
    code: bytes
    live: frozenset

    @property
    def truth(self):
        lo, hi = self.bounds
        if lo == hi == 0:
            return False
        return True if lo > 0 or hi < 0 else None

    def decimal(self):
        lo, hi = self.bounds
        if lo == hi:
            return Text.constant(str(lo))
        # At most 255 expression words, hence at most 128 int64 leaves.
        # Avoid decimal conversion even with a low int_max_str_digits.
        bits = max(abs(lo), abs(hi)).bit_length()
        digits = (bits * 30103 + 99999) // 100000  # upper bound on log10(2)
        return Text(DIGITS | frozenset('-' if lo < 0 else ''),
                    (1, digits + (lo < 0)))


ZERO_VALUE = Integer((0, 0), (ZERO,), bytes((ZERO, 0)), frozenset())


def combine(op, left, right):
    a, b = left.bounds
    c, d = right.bounds
    same = left.key == right.key
    if op == SUB and same:
        return ZERO_VALUE
    if op == MUL and (left.truth is False or right.truth is False):
        return ZERO_VALUE
    if op in (ADD, SUB) and right.truth is False:
        return left
    if op == ADD and left.truth is False:
        return right
    if op == ADD:
        bounds = a+c, b+d
    elif op == SUB:
        bounds = a-d, b-c
    elif same:
        bounds = (0 if a <= 0 <= b else min(a*a, b*b), max(a*a, b*b))
    else:
        corners = a*c, a*d, b*c, b*d
        bounds = min(corners), max(corners)
    # Canonicalize identity only. Preserve instruction and exception order.
    x, y = left.key, right.key
    if op in (ADD, MUL) and x > y:
        x, y = y, x
    return Integer(bounds, (op, x, y), left.code + right.code + bytes((op, 0)),
                   left.live | right.live)


@dataclass(frozen=True, slots=True)
class Proof:
    paths: tuple
    result: Integer
    code: bytes

    @property
    def demands(self):
        return tuple(READ_VALUE if i in self.result.live else CHECK_ONLY
                     for i in range(len(self.paths)))

    @property
    def validation_only(self):
        return tuple(p for p,d in zip(self.paths, self.demands) if d == CHECK_ONLY)

    def row_text(self, spec):
        strings, _, code = spec
        row = Text.constant('')
        for op, arg in zip(code[::2], code[1::2]):
            if op == LITERAL:
                row += Text.constant(strings[arg])
            elif op == DECIMAL and arg == 0:
                row += self.result.decimal()
            else:
                raise ValueError('expected a single integer column')
        return row


def analyze(plan):
    if plan.roots != b'\x01' or plan.graph or plan.code[::2].count(SUM) != 1:
        raise ValueError('expected one unconditional result')
    stack = []
    for op, arg in zip(plan.code[::2], plan.code[1::2]):
        if op == LOAD:
            stack.append(Integer(I64, (LOAD, arg), bytes((LOAD, arg)), frozenset([arg])))
        elif op == ZERO:
            stack.append(ZERO_VALUE)
        elif op in (ADD, SUB, MUL):
            right = stack.pop()
            stack.append(combine(op, stack.pop(), right))
        elif op != SUM:
            raise ValueError('unknown instruction')
    value, = stack
    proof = Proof(plan.paths, value, value.code + bytes((SUM, 0)))
    guards = b''.join(bytes((CHECK, i)) for i,d in enumerate(proof.demands)
                      if d == CHECK_ONLY)
    return replace(proof, code=guards + proof.code) if guards else proof


@dataclass(frozen=True)
class ProvenProjection(Projection):
    proof: Proof

    def output(self, destination, header=True):
        spec = super().output(destination, header)
        row = self.proof.row_text(spec)
        if row.literal is None:
            return spec
        # The original output compiler already escaped the label and
        # constructed the framing. Fuse the whole row into one literal.
        return spec[0][:3] + (row.literal,), (), bytes((LITERAL, 3))


def optimize(projection):
    plan = projection.plan
    proof = analyze(plan)
    if proof.code != plan.code:
        program = _unified.compile(plan.edges, proof.code, -1, True, plan.roots, plan.graph)
        # Keep original bytecode for Python replay, including all field reads.
        plan = replace(plan, program=program)
    return ProvenProjection(plan, projection.names, projection.text,
                            projection.columns, proof)
