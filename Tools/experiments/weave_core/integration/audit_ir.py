"""Executable IR audit. Reference semantics for finite examples, outside the runtime."""
import ast
import csv
from dataclasses import dataclass
from fractions import Fraction
from html import escape
from io import StringIO
from itertools import permutations
import json
import math
import operator as op
from pathlib import Path
import runpy
from xml.etree import ElementTree as ET

from _weave import core
from _weave.records import reduction
from _weave_core import weave

HERE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Ref:
    name: object


@dataclass(frozen=True)
class Apply:
    fn: str
    args: tuple


@dataclass(frozen=True)
class Choose:
    test: object
    yes: object
    no: object


@dataclass(frozen=True)
class Fold:
    seq: object
    seed: object
    item: Ref
    state: Ref
    step: object


def call(fn, *args):
    return Apply(fn, args)


# Scalars are strict, evaluated left to right. Enumeration and reads are
# explicit so the primitive table does not contain report or solver callbacks.
OPS = dict(add=op.add, sub=op.sub, mul=op.mul, div=op.truediv, at=op.getitem,
           lt=op.lt, le=op.le, eq=op.eq, ne=op.ne, gt=op.gt, ge=op.ge,
           pair=lambda x, y: (x, y), one=lambda x: (x,), truth=bool,
           negate=op.not_, indices=range, size=len, decimal=str, binary64=float,
           rational=Fraction, utf8=str.encode, escape=escape, orders=permutations)


class Machine:
    def __init__(self, **ops):
        self.ops = OPS | ops
        self.steps = 0

    def run(self, expr, env):
        if isinstance(expr, Ref):
            return env[expr]
        if isinstance(expr, Apply):
            self.steps += 1
            return self.ops[expr.fn](*(self.run(arg, env) for arg in expr.args))
        if isinstance(expr, Choose):
            self.steps += 1
            return self.run(expr.yes if self.run(expr.test, env) else expr.no, env)
        if isinstance(expr, Fold):
            self.steps += 1
            seq = self.run(expr.seq, env)
            state = self.run(expr.seed, env)
            for item in seq:
                self.steps += 1
                state = self.run(expr.step, env | {expr.item: item, expr.state: state})
            return state
        return expr


def without_choices(expr):
    """Eliminate each conditional without duplicating its test or forcing both arms."""
    if isinstance(expr, Apply):
        return call(expr.fn, *map(without_choices, expr.args))
    if isinstance(expr, Fold):
        return Fold(without_choices(expr.seq), without_choices(expr.seed),
                    expr.item, expr.state, without_choices(expr.step))
    if not isinstance(expr, Choose):
        return expr
    # Fresh names avoid capturing a reference in either arm. The temporary
    # option starts empty. Exactly one zero-or-one trip fold writes a value.
    flag, unused, acc = (Ref(object()) for _ in range(3))
    once = call('one', call('truth', without_choices(expr.test)))
    yes = Fold(call('indices', flag), (), unused, acc,
               call('one', without_choices(expr.yes)))
    either = Fold(call('indices', call('negate', flag)), yes, unused, acc,
                  call('one', without_choices(expr.no)))
    return call('at', Fold(once, (), flag, acc, either), 0)


def counts(expr):
    if isinstance(expr, Apply):
        children = expr.args
    elif isinstance(expr, Fold):
        children = (expr.seq, expr.seed, expr.step)
    elif isinstance(expr, Choose):
        children = (expr.test, expr.yes, expr.no)
    else:
        return 0
    return 1 + sum(map(counts, children))


rows, row, state = map(Ref, ('rows', 'row', 'state'))


def report(plan):
    """Lower the actual recognized benchmark subset. Bind the reader separately."""
    source, dest, expressions, where, tests, attrs, render = plan
    (prefix, sep, suffix), parts = render
    if where is not None and set(tests) != {where}:
        raise ValueError('audit expects a single comparison')

    def value(expr):
        match expr:
            case ast.Name(key):
                return call('read', row, key, 'integer')
            case ast.BinOp(left, ast.Mult(), right):
                return call('mul', value(left), value(right))
            case _:
                raise ValueError('outside audited formula grammar')

    body = ''
    for kind, arg in parts:
        if kind == 'literal':
            part = arg
        elif kind == 'decimal':
            part = call('decimal', value(ast.parse(expressions[arg], mode='eval').body))
        elif kind in ('escape', 'noquote'):
            part = call('escape', call('read', row, arg, 'text'), kind == 'escape')
        else:
            raise ValueError(kind)
        body = call('add', body, part)
    # Track the next separator independently of the accumulated string.
    out = call('add', call('at', state, 0), call('at', state, 1))
    step = call('pair', call('add', out, body), sep)
    if where:
        cmp, rhs = tests[where]
        test = call(('lt', 'le', 'eq', 'ne', 'gt', 'ge')[cmp],
                    call('read', row, where, 'integer'), rhs)
        step = Choose(test, step, state)
    result = call('add', call('at', Fold(rows, (prefix, ''), row, state, step), 0), suffix)
    if dest == 'html-utf8':
        result = call('utf8', result)
    return result


def run_report(plan, expr, doc):
    source, _, _, _, _, attrs, _ = plan
    if source == 'csv':
        data = csv.DictReader(StringIO(doc, newline=''))
    elif source == 'xml':
        data = ET.fromstring(doc).findall('row')
    else:
        data = json.loads(doc)

    def read(record, key, kind):
        if source == 'xml':
            v = record.attrib[key] if key in attrs else record.findtext(key)
        else:
            v = record[key]
        if kind == 'integer':
            if source != 'json':
                return int(v)
            if type(v) is not int:
                raise ValueError('outside exact integer domain')
        return v

    engine = Machine(read=read)
    return engine.run(expr, {rows: data}), engine.steps


def check_reports():
    path = HERE / 'bench_sources.py'
    fixtures = runpy.run_path(str(path))
    definitions = ast.parse(path.read_text()).body
    plans = {fn.name: spec[0] for fn in definitions if isinstance(fn, ast.FunctionDef)
             and (spec := reduction(fn))}
    bodies = {name: report(plan) for name, plan in plans.items()}
    assert len(bodies) == 5 and len(set(bodies.values())) == 2
    docs = fixtures['documents']([dict(name='🌾 & <', q=i, price=7) for i in range(32)])
    for name, plan in plans.items():
        doc = dict(zip(('csv', 'json', 'xml'), docs))[plan[0]]
        expected = fixtures[name](doc)
        native = weave.inferred(*plan)(doc)
        expr = bodies[name]
        smaller = without_choices(expr)
        a, steps = run_report(plan, expr, doc)
        b, lowered_steps = run_report(plan, smaller, doc)
        assert expected == native == a == b
        print(name, 'nodes', counts(expr), counts(smaller), 'steps', steps, lowered_steps)
    # The rejected row must not touch missing text or arithmetic operands.
    for expr in (bodies['json_page'], without_choices(bodies['json_page'])):
        assert run_report(plans['json_page'], expr, '[{"q":0}]')[0] == b'<ul></ul>'


def check_numeric():
    for policy, sink, conversion in [('python', 'float64', 'binary64'),
                                     ('exact', 'rational', 'rational')]:
        for symbol in '+-*/':
            plan = core.compile_numeric(f'float(x){symbol}float(y)',
                                        policy=policy, destination=sink)
            stack = []
            for word, key in plan.code:
                if word == 'FLOAT':
                    stack.append(call(conversion, call('at', row, key)))
                else:
                    right = stack.pop()
                    stack.append(call(word.lower(), stack.pop(), right))
            assert len(stack) == 1
            for x, y in [('1', '3'), ('0.1', '0.2'), ('-12.75', '8')]:
                data = dict(x=x, y=y)
                wanted = plan(data)
                result = Machine().run(stack[0], {row: data})
                assert type(result) is type(wanted) and result == wanted
    print('numeric programs: 24 finite comparisons')


def check_math():
    # Hand-written denotations. No moments, window or assignment-sum opcode.
    x, y, i, j, perm, inner = map(Ref, ('x', 'y', 'i', 'j', 'perm', 'inner'))
    diff = call('sub', x, y)
    pair = Fold(rows, 0, x, state, Fold(rows, state, y, inner,
                call('add', inner, call('mul', diff, diff))))
    width = Ref('width')
    starts = call('indices', call('add', call('sub', call('size', rows), width), 1))
    window = Fold(call('indices', i, call('add', i, width)), 0, j, inner,
                  call('add', inner, call('at', rows, j)))
    windows = Fold(starts, (), i, state, call('add', state, call('one', window)))
    cost = call('at', call('at', rows, i), call('at', perm, i))
    domain = call('indices', call('size', rows))
    subtotal = Fold(domain, 0, i, inner, call('add', inner, cost))
    total = Fold(call('orders', domain), 0, perm, state, call('add', state, subtotal))
    machine = Machine()
    for n in range(1, 8):
        data = [k*k - 3 for k in range(n)]
        assert machine.run(pair, {rows: data}) == 2*(n*sum(t*t for t in data)-sum(data)**2)
        for w in range(1, n+1):
            expected = tuple(sum(data[k:k+w]) for k in range(n-w+1))
            assert machine.run(windows, {rows: data, width: w}) == expected
        matrix = [[100 + 3*abs(a-b) for b in range(n)] for a in range(n)]
        assert machine.run(total, {rows: matrix}) == math.factorial(n-1)*sum(map(sum, matrix))
    print('math: 7 pair contractions, 28 windows, 7 assignment totals')


def check_laziness():
    for flag in (False, True):
        for lower in (lambda x: x, without_choices):
            events = []
            def observe(tag, value):
                events.append(tag)
                return value
            expr = Choose(call('observe', 'test', flag), call('observe', 'yes', None),
                          call('observe', 'no', ()))
            value = Machine(observe=observe).run(lower(expr), {})
            assert events == ['test', 'yes' if flag else 'no']
            assert value == (None if flag else ())
    print('conditional: test once and exactly one arm, even for None and ()')


def check_obligations():
    # A constant result can have a nonempty validation set.
    plan = core.compile('q*p-p*q')
    assert set(plan.proof.validation_only) == {('q',), ('p',)}
    native = plan.bind('dict', 'sum').native
    assert native([dict(q=5, p=9)]) == 0
    assert native([dict(q=5)]) is NotImplemented
    # A missing operand after cancellation must still raise, but only if
    # the original predicate selected this row. Sequence via strict pairing.
    checked = call('at', call('pair', call('at', row, 'p'), 0), 1)
    expr = Choose(call('at', row, 'q'), checked, 0)
    for candidate in (expr, without_choices(expr)):
        machine = Machine()
        assert machine.run(candidate, {row: dict(q=0)}) == 0
        try:
            machine.run(candidate, {row: dict(q=1)})
        except KeyError as exc:
            assert exc.args == ('p',)
        else:
            raise AssertionError('lost conditional validation')
    # Last-key and first-child rules are incompatible on the same logical key.
    assert json.loads('{"x":1,"x":2}')['x'] == 2
    assert ET.fromstring('<r><x>1</x><x>2</x></r>').findtext('x') == '1'
    print('obligations: cancelled values, skipped reads, duplicate resolution')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O')
    check_reports()
    check_numeric()
    check_math()
    check_laziness()
    check_obligations()
