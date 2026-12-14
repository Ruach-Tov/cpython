"""Compile record-relative paths and integer reductions without evaluating source."""
import ast
import operator
from xml.etree import ElementTree as ET

import _demand

LOAD, ADD, SUB, MUL, SUM = range(1, 6)
OPS = {ast.Add: ADD, ast.Sub: SUB, ast.Mult: MUL}
ARITH = {ADD: operator.add, SUB: operator.sub, MUL: operator.mul}


def compile_plan(record, fields, *expressions):
    """Paths are tuples of literal names. A final @name selects an attribute."""
    if type(record) is not str or not record or not expressions:
        raise ValueError('expected a record name and reductions')
    paths = {}
    code = bytearray()

    def emit(node):
        if isinstance(node, ast.Name) and node.id in fields:
            path = fields[node.id]
            if (type(path) is not tuple or not path or
                    any(type(s) is not str or not s or s == '@' for s in path) or
                    any(s.startswith('@') for s in path[:-1])):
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
                attr = part.startswith('@')
                edges.append([states[path[:i]], part[1:] if attr else part, int(attr), -1])
        edges[states[path]-1][3] = slot
    return Plan(record, tuple(paths), tuple(map(tuple, edges)), bytes(code))


class Plan:
    def __init__(self, record, paths, edges, code):
        self.record, self.paths, self.edges, self.code = record, paths, edges, code
        self._program = _demand.compile(record, edges, code)

    def reference(self, document):
        root = ET.fromstring(document)
        totals = [0] * self.code[::2].count(SUM)
        for row in root:
            if row.tag != self.record:
                continue
            values = []
            for path in self.paths:
                nodes = [row]
                for name in path:
                    if name.startswith('@'):
                        raw = next((n.attrib[name[1:]] for n in nodes if name[1:] in n.attrib), None)
                        break
                    nodes = [child for n in nodes for child in n if child.tag == name]
                else:
                    raw = (nodes[0].text or '') if nodes else None
                values.append(int(raw))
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

    def parser(self):
        parser = ET.XMLParser(target=_demand.target(self._program))
        parser._select_text(_demand.TEXT, True)
        parser._select_events(_demand.EVENTS)
        return parser

    def __call__(self, document):
        if type(document) is not str:
            raise TypeError('expected a complete str document')
        result = ET.fromstring(document, parser=self.parser())
        return self.reference(document) if result is NotImplemented else result
