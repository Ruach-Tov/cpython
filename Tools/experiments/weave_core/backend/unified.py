"""Compile record-relative paths and integer reductions without evaluating source."""
import ast
import operator
from xml.etree import ElementTree as ET

import csv
from dataclasses import dataclass
import io
import json

from . import _unified, _xml
from .readers import decoder_for

def _stock_dialect():
    try:
        d = csv.get_dialect('excel')
    except csv.Error:
        return None
    if (d.delimiter, d.quotechar, d.escapechar, d.doublequote, d.skipinitialspace,
            d.quoting, d.strict) == (',', '"', None, True, False, csv.QUOTE_MINIMAL, False):
        return d
    return None


_EXCEL = _stock_dialect()

LOAD, ADD, SUB, MUL, SUM = range(1, 6)
ZERO = 6
OPS = {ast.Add: ADD, ast.Sub: SUB, ast.Mult: MUL}
ARITH = {ADD: operator.add, SUB: operator.sub, MUL: operator.mul}


def compile_plan(fields, *expressions, where=None, withdraw=True):
    """Compile logical field paths before choosing a producer."""
    if not expressions:
        raise ValueError('expected at least one reduction')
    paths = {}
    code = bytearray()

    def emit(node):
        if isinstance(node, ast.Name) and node.id in fields:
            path = fields[node.id]
            if (type(path) is not tuple or not path or
                    any(type(s) is not str or not s for s in path)):
                raise ValueError('invalid field path')
            slot = paths.setdefault(path, len(paths))
            if slot >= 32:
                raise ValueError('at most 32 unique fields')
            code.extend((LOAD, slot))
        elif isinstance(node, ast.Constant) and type(node.value) is int and node.value == 0:
            code.extend((ZERO, 0))
        elif isinstance(node, ast.BinOp) and type(node.op) in OPS:
            emit(node.left)
            emit(node.right)
            code.extend((OPS[type(node.op)], 0))
        else:
            raise ValueError('expected known fields and +, - or *')

    for expr in expressions:
        emit(ast.parse(expr, mode='eval').body)
        code.extend((SUM, 0))

    # A decision is a field test with two continuation indices.
    # 0 rejects and 1 accepts. Intern identical continuations across sums.
    conditions = where if type(where) is tuple else (where,) * len(expressions)
    if len(conditions) != len(expressions):
        raise ValueError('expected one condition per output')
    nodes = {}

    def branch(node, no, yes):
        if isinstance(node, ast.Name) and node.id in fields:
            emit(node)
            slot = code[-1]
            del code[-2:]
            key = (slot, no, yes)
            index = nodes.setdefault(key, len(nodes)+2)
            if index >= 66:
                raise ValueError('at most 64 predicate tests')
            return index
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return branch(node.operand, yes, no)
        if isinstance(node, ast.BoolOp):
            last = branch(node.values[-1], no, yes)
            for item in reversed(node.values[:-1]):
                if isinstance(node.op, ast.And):
                    last = branch(item, no, last)
                else:
                    last = branch(item, last, yes)
            return last
        raise ValueError('conditions support field names, and, or, not')

    def decision(condition):
        if condition is None:
            return 1
        if type(condition) is not str:
            raise ValueError('expected a condition string or None')
        if condition in fields:
            return branch(ast.Name(condition, ast.Load()), 0, 1)
        try:
            test = ast.parse(condition, mode='eval').body
        except SyntaxError as exc:
            raise ValueError('invalid condition') from exc
        return branch(test, 0, 1)

    # Optional source form. Parse a restricted lambda as data and never
    # call user code. Formal names are field aliases, with no free names.
    fn = None
    if type(where) is str and where not in fields:
        try:
            fn = ast.parse(where, mode='eval').body
        except SyntaxError as exc:
            raise ValueError('invalid condition') from exc
    if isinstance(fn, ast.Lambda):
        args = fn.args
        names = {a.arg for a in args.args}
        if (args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg
                or args.defaults or not names.issubset(fields)
                or any(n.id not in names for n in ast.walk(fn.body) if isinstance(n, ast.Name))):
            raise ValueError('expected only field parameters in decision lambda')
        bodies = fn.body.elts if isinstance(fn.body, ast.Tuple) else [fn.body] * len(expressions)
        if len(bodies) != len(expressions):
            raise ValueError('expected one decision per reduction')
        roots = bytes(branch(body, 0, 1) for body in bodies)
    else:
        roots = bytes(decision(c) for c in conditions)
    graph = bytes(x for node in nodes for x in node)
    # State zero is the record. Emit each common prefix just once.
    states = {(): 0}
    edges = []
    for path, slot in paths.items():
        for i, part in enumerate(path):
            prefix = path[:i+1]
            if prefix not in states:
                states[prefix] = len(states)
                edges.append([states[path[:i]], part, -1])
        edges[states[path]-1][2] = slot
    edges = tuple(map(tuple, edges))
    code = bytes(code)
    program = _unified.compile(edges, code, -1, withdraw, roots, graph)
    return Plan(tuple(paths), edges, code, program, -1, roots, graph)


@dataclass(frozen=True, slots=True)
class Plan:
    paths: tuple
    edges: tuple
    code: bytes
    program: object
    guard: int = -1
    roots: bytes = b""
    graph: bytes = b""

    def decide(self, known):
        """Inspect payload demands and outstanding tests for a partial record."""
        seen = truth = 0
        for name, value in known.items():
            path = (name,) if type(name) is str else name
            bit = 1 << self.paths.index(path)
            if type(value) not in (bool, int) or seen & bit:
                raise ValueError('expected one boolean or integer per known test')
            seen |= bit
            if value:
                truth |= bit
        required, possible, waiting, enabled = _unified.decide(self.program, seen, truth)

        def names(bits):
            return frozenset(p for i, p in enumerate(self.paths) if bits & (1 << i))
        return Decision(names(required), names(possible & ~required), names(waiting),
                        tuple(i for i in range(self.code[::2].count(SUM)) if enabled & (1 << i)))

    def json(self):
        decoder = decoder_for(self.program)

        def native(doc):
            if doc.startswith('\ufeff'):
                return NotImplemented
            try:
                return decoder.decode(doc)
            except NotImplementedError:
                return NotImplemented

        def read(row, path):
            for key in path:
                row = row[key]
            return row

        return Bound(self, native, lambda doc: self.evaluate(json.loads(doc), read))

    def csv(self, columns=None):
        """Default to dotted paths. Explicit mappings use logical path tuples."""
        columns = {} if columns is None else columns
        headers = tuple(columns.get(p, '.'.join(p)) for p in self.paths)
        if any(type(h) is not str for h in headers) or len(set(headers)) != len(headers):
            raise ValueError('supply distinct string column names')
        mapping = dict(zip(self.paths, headers))

        def native(doc):
            if _EXCEL is None or csv.get_dialect('excel') is not _EXCEL:
                return NotImplemented
            return _unified.csv(self.program, doc, headers, csv.field_size_limit())

        def reference(doc):
            rows = csv.DictReader(io.StringIO(doc, newline=''))
            return self.evaluate(rows, lambda row, p: int(row[mapping[p]]))

        return Bound(self, native, reference)

    def xml(self, record='row', attributes=()):
        attributes = frozenset(attributes)
        if not attributes.issubset(self.paths) or any(
                path[:i] in attributes for path in self.paths for i in range(1, len(path))):
            raise ValueError('attributes must be demanded leaves')
        mask = sum(1 << i for i, p in enumerate(self.paths) if p in attributes)

        def native(doc):
            target = _unified.target(self.program, record, mask)
            parser = _xml.XMLParser(target=target)
            parser._select_text(_unified.TEXT, True)
            parser._select_events(_unified.EVENTS)
            return ET.fromstring(doc, parser=parser)

        def read(row, path):
            nodes = [row]
            for i, name in enumerate(path):
                if i == len(path)-1 and path in attributes:
                    return int(next((n.attrib[name] for n in nodes if name in n.attrib), None))
                nodes = [child for n in nodes for child in n if child.tag == name]
            return int((nodes[0].text or '') if nodes else None)

        def reference(doc):
            return self.evaluate((r for r in ET.fromstring(doc) if r.tag == record), read)

        return Bound(self, native, reference)

    def evaluate(self, rows, read):
        totals = [0] * self.code[::2].count(SUM)
        for row in rows:
            cache = {}

            def get(i):
                if i not in cache:
                    cache[i] = read(row, self.paths[i])
                return cache[i]

            def enabled(out):
                if not self.roots:  # Earlier two-field frontend
                    return self.guard < 0 or bool(get(self.guard))
                pc = self.roots[out]
                while pc >= 2:
                    pos = (pc - 2) * 3
                    pc = self.graph[pos + 1 + bool(get(self.graph[pos]))]
                return pc

            stack = []
            out = 0
            active = enabled(out)
            for op, arg in zip(self.code[::2], self.code[1::2]):
                if op == SUM:
                    if active:
                        totals[out] += stack.pop()
                    out += 1
                    if out < len(totals):
                        active = enabled(out)
                elif active:
                    if op == ZERO:
                        stack.append(0)
                    elif op == LOAD:
                        stack.append(get(arg))
                    else:
                        right = stack.pop()
                        stack[-1] = ARITH[op](stack[-1], right)
        return tuple(totals)


@dataclass(frozen=True, slots=True)
class Decision:
    required: frozenset
    conditional: frozenset
    waiting: frozenset
    enabled: tuple


@dataclass(frozen=True, slots=True)
class Bound:
    plan: Plan
    native: object
    reference: object

    def __call__(self, doc):
        if type(doc) is not str:
            raise TypeError('expected a complete str document')
        result = self.native(doc)
        return self.reference(doc) if result is NotImplemented else result
