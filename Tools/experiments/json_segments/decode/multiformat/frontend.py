"""Narrow opt-in AST frontend for trusted modules. Keep the original fallback."""
import ast
import builtins
import csv
import io
import json
import sys
from xml.etree import ElementTree as ET

import weave

_SUM, _INT = sum, int
_LOADS, _READER, _STRING, _XML = json.loads, csv.DictReader, io.StringIO, ET.fromstring
_DIALECT = csv.get_dialect('excel')
_SOURCES = {
    'csv': "csv.DictReader(io.StringIO({}, newline=''))",
    'json': 'json.loads({})',
    'xml': 'ET.fromstring({})',
}


def matches(node, expr):
    return ast.compare(node, ast.parse(expr, mode='eval').body)


def describe(fn):
    args = fn.args
    if (fn.decorator_list or fn.type_params or len(fn.body) != 1
            or args.kwonlyargs or args.vararg or args.kwarg
            or len(args.args + args.posonlyargs) != 1):
        return
    arg = (args.args + args.posonlyargs)[0].arg
    if arg in ('json', 'csv', 'io', 'ET', 'int', 'sum'):
        return
    match fn.body[0]:
        case ast.Return(ast.Call(ast.Name('sum'), [ast.GeneratorExp(elt, [loop])], [])):
            pass
        case _:
            return
    if loop.is_async or not isinstance(loop.target, ast.Name) or loop.target.id == 'int':
        return
    row = loop.target.id
    source = next((kind for kind, fmt in _SOURCES.items()
                   if matches(loop.iter, fmt.format(arg))), None)
    if source is None:
        return
    record = 'row'
    if source == 'xml':
        match loop.ifs:
            case [ast.Compare(tag, [ast.Eq()], [ast.Constant(str(value))])]:
                if not matches(tag, row+'.tag'):
                    return
                record = value
            case _:
                return
    elif loop.ifs:
        return
    names = []
    modes = set()

    def lower(expr):
        if isinstance(expr, ast.BinOp) and type(expr.op) in weave.OPS:
            return ast.BinOp(lower(expr.left), expr.op, lower(expr.right))
        if source != 'json':
            match expr:
                case ast.Call(ast.Name('int'), [inner], []):
                    expr = inner
                case _:
                    raise ValueError
        match expr:
            case ast.Subscript(base, ast.Constant(str(key))):
                if source == 'xml' and matches(base, row+'.attrib'):
                    modes.add('xml_attributes')
                elif source != 'xml' and matches(base, row):
                    modes.add(source)
                else:
                    raise ValueError
            case ast.Call(method, [ast.Constant(str(key))], []):
                if source != 'xml' or not matches(method, row+'.findtext') or not key.isidentifier():
                    raise ValueError
                modes.add('xml_children')
            case _:
                raise ValueError
        if key not in names:
            names.append(key)
        if len(names) > 2:
            raise ValueError
        return ast.Name('ab'[names.index(key)], ast.Load())

    try:
        code = weave.compile_sum(ast.unparse(lower(elt)))
    except ValueError:
        return
    if len(modes) == 1:
        return arg, (code, modes.pop(), *names, record)


def guard(ns, kind, text):
    if (type(text) is not str or sys.gettrace() or sys.getprofile()
            or ns.get('sum', builtins.sum) is not _SUM or builtins.sum is not _SUM):
        return False
    if kind == 'json':
        return ns.get('json') is json and vars(json).get('loads') is _LOADS
    if ns.get('int', builtins.int) is not _INT or builtins.int is not _INT:
        return False
    if kind == 'csv':
        return (ns.get('csv') is csv and ns.get('io') is io
                and vars(csv).get('DictReader') is _READER
                and vars(io).get('StringIO') is _STRING
                and csv.get_dialect('excel') is _DIALECT)
    return ns.get('ET') is ET and vars(ET).get('fromstring') is _XML


def compile_module(data, path):
    tree = ast.parse(data, path)
    plans = {}
    for fn in tree.body:
        if not isinstance(fn, ast.FunctionDef):
            continue
        desc = describe(fn)
        if desc is None:
            continue
        arg, plan = desc
        slot = '.weave.' + str(len(plans))
        plans[slot] = plan
        valid = ast.Call(ast.Name('.valid', ast.Load()),
                         [ast.Constant(plan[1]), ast.Name(arg, ast.Load())], [])
        call = ast.Call(ast.Name(slot, ast.Load()), [ast.Name(arg, ast.Load())], [])
        fn.body.insert(0, ast.copy_location(ast.If(valid, [ast.Return(call)], []), fn.body[0]))
    return compile(ast.fix_missing_locations(tree), path, 'exec', dont_inherit=True), plans


def load(data, path):
    code, plans = compile_module(data, path)
    ns = {'__name__': 'weave_demo'}
    ns['.valid'] = lambda kind, text: guard(ns, kind, text)
    for slot, (wire, kind, a, b, record) in plans.items():
        ns[slot] = weave.bind(wire, kind, a, b, record=record)
    exec(code, ns)
    return ns
