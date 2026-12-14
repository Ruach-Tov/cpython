"""Compile one two-input integer expression and bind it to record producers."""
import ast
import csv
from functools import partial
import io
import json
import operator
from xml.etree import ElementTree as ET

import _weave_formats as native

LOAD, ADD, SUB, MUL, SUM = range(1, 6)
OPS = {ast.Add: ADD, ast.Sub: SUB, ast.Mult: MUL}
ARITHMETIC = {ADD: operator.add, SUB: operator.sub, MUL: operator.mul}


def compile_sum(expression='a * b'):
    """Emit immutable two-byte instructions. No Python expression is evaluated."""
    code = bytearray()

    def emit(node):
        if isinstance(node, ast.Name) and node.id in ('a', 'b'):
            code.extend((LOAD, int(node.id == 'b')))
        elif isinstance(node, ast.BinOp) and type(node.op) in OPS:
            emit(node.left)
            emit(node.right)
            code.extend((OPS[type(node.op)], 0))
        else:
            raise ValueError('expected a, b and binary +, -, *')

    emit(ast.parse(expression, mode='eval').body)
    code.extend((SUM, 0))
    if len(code) > 64 or {i for op, i in zip(code[::2], code[1::2]) if op == LOAD} != {0, 1}:
        raise ValueError('use both operands and at most 32 instructions')
    return bytes(code)


def _evaluate(code, read):
    stack = []
    for op, arg in zip(code[::2], code[1::2]):
        if op == LOAD:
            stack.append(read(arg))
        elif op == SUM:
            return stack[0]
        else:
            right = stack.pop()
            stack[-1] = ARITHMETIC[op](stack[-1], right)


def bind(code, source, left, right, *, record='row'):
    """Return a callable for complete, rewindable str documents."""
    if type(code) is not bytes or any(type(x) is not str for x in (left, right, record)):
        raise TypeError('expected bytes and exact str names')
    keys = (left, right)
    product = code == bytes((LOAD,0,LOAD,1,MUL,0,SUM,0))
    # Validate even if the first document will require Python fallback.
    native.validate(code)
    if source == 'json':
        decoder = json.JSONDecoder()
        decoder.scan_once = partial(decoder.scan_once, _fields=frozenset(keys),
                                    _sum_products=(*keys, code))

        def run(text):
            if type(text) is str and not text.startswith('\ufeff'):
                try:
                    value = decoder.decode(text)
                except NotImplementedError:
                    value = NotImplemented
                if value is not NotImplemented:
                    return value
            return sum(_evaluate(code, lambda i: row[keys[i]]) for row in json.loads(text))

    elif source == 'csv':
        def run(text):
            if type(text) is not str:
                raise TypeError('expected exact str CSV document')
            value = native.csv_sum(text, left, right, code, csv.field_size_limit())
            if value is not NotImplemented:
                return value
            rows = csv.DictReader(io.StringIO(text, newline=''), dialect=csv.excel)
            if product:
                return sum(int(row[left]) * int(row[right]) for row in rows)
            return sum(_evaluate(code, lambda i: int(row[keys[i]])) for row in rows)

    elif source in ('xml_attributes', 'xml_children'):
        children = source == 'xml_children'

        def read(row, key):
            if children:
                return int(next((c.text for c in row if c.tag == key), None))
            return int(row.attrib[key])

        def run(text):
            target = native.xml_target(record, left, right, code, children)
            value = ET.fromstring(text, parser=ET.XMLParser(target=target))
            if value is not NotImplemented:
                return value
            root = ET.fromstring(text)
            return sum(_evaluate(code, lambda i: read(row, keys[i]))
                       for row in root if row.tag == record)

    else:
        raise ValueError(source)
    return run
