"""Compile record-relative paths and integer reductions without evaluating source."""
import ast
import operator
from xml.etree import ElementTree as ET

import csv
from dataclasses import dataclass
from functools import partial
import io
import json
import _unified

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
OPS = {ast.Add: ADD, ast.Sub: SUB, ast.Mult: MUL}
ARITH = {ADD: operator.add, SUB: operator.sub, MUL: operator.mul}


def compile_plan(fields, *expressions):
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
        elif isinstance(node, ast.BinOp) and type(node.op) in OPS:
            emit(node.left)
            emit(node.right)
            code.extend((OPS[type(node.op)], 0))
        else:
            raise ValueError('expected known fields and +, - or *')

    for expr in expressions:
        emit(ast.parse(expr, mode='eval').body)
        code.extend((SUM, 0))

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
    return Plan(tuple(paths), edges, code, _unified.compile(edges, code))


@dataclass(frozen=True, slots=True)
class Plan:
    paths: tuple
    edges: tuple
    code: bytes
    program: object

    def json(self):
        decoder = json.JSONDecoder()
        decoder.scan_once = partial(decoder.scan_once, _demand=self.program)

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
            parser = ET.XMLParser(target=target)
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
            values = [read(row, path) for path in self.paths]
            stack = []
            out = 0
            for op, arg in zip(self.code[::2], self.code[1::2]):
                if op == LOAD:
                    stack.append(values[arg])
                elif op == SUM:
                    totals[out] += stack.pop()
                    out += 1
                else:
                    right = stack.pop()
                    stack[-1] = ARITH[op](stack[-1], right)
        return tuple(totals)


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
