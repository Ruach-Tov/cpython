"""Opt-in lowering for small trusted XML sum functions in a demo module."""
import ast
from xml.etree import ElementTree as ET

import demand
import frontend

_parser = ET.XMLParser


def describe(fn):
    args = fn.args
    params = args.posonlyargs + args.args
    if (fn.decorator_list or fn.type_params or len(params) != 1 or args.kwonlyargs
            or args.vararg or args.kwarg or len(fn.body) != 1
            or not isinstance(fn.body[0], ast.Return)):
        return
    arg = params[0].arg
    if arg in ('ET', 'sum', 'int'):
        return
    value = fn.body[0].value
    many = isinstance(value, ast.Tuple)
    expressions = []
    fields = {}
    record = None

    def lower(node, row):
        if isinstance(node, ast.BinOp) and type(node.op) in demand.OPS:
            return ast.BinOp(lower(node.left, row), node.op, lower(node.right, row))
        match node:
            case ast.Call(ast.Name('int'), [ast.Subscript(
                    ast.Attribute(ast.Name(r), 'attrib'), ast.Constant(str(key)))], []) if r == row:
                path = ('@' + key,)
            case ast.Call(ast.Name('int'), [ast.Call(
                    ast.Attribute(ast.Name(r), 'findtext'), [ast.Constant(str(key))], [])], []) if r == row:
                path = tuple(key.split('/'))
                if not all(s.isidentifier() for s in path):
                    raise ValueError
            case _:
                raise ValueError
        label = 'v' + str(len(fields))
        fields[label] = path
        return ast.Name(label, ast.Load())

    try:
        for expr in (value.elts if many else [value]):
            match expr:
                case ast.Call(ast.Name('sum'), [ast.GeneratorExp(body, [loop])], []):
                    pass
                case _:
                    return
            if (loop.is_async or not isinstance(loop.target, ast.Name) or loop.target.id == 'int'
                    or not frontend.matches(loop.iter, 'ET.fromstring('+arg+')')):
                return
            row = loop.target.id
            match loop.ifs:
                case [ast.Compare(ast.Attribute(ast.Name(r), 'tag'), [ast.Eq()],
                                  [ast.Constant(str(tag))])] if r == row:
                    if record is not None and record != tag:
                        return
                    record = tag
                case _:
                    return
            expressions.append(ast.unparse(lower(body, row)))
        return arg, many, demand.compile_plan(record, fields, *expressions)
    except (ValueError, OverflowError):
        return


def load(source, path='<demand>'):
    tree = ast.parse(source, path)
    ns = {'__name__': 'demand_demo'}
    plans = {}

    def attempt(plan, many, doc):
        if (ET.XMLParser is not _parser or not hasattr(_parser, '_select_events')
                or not frontend.guard(ns, 'xml', doc)):
            return None
        result = ET.fromstring(doc, parser=plan.parser())
        if result is NotImplemented:
            return None
        return result if many else result[0]

    for fn in tree.body:
        if not isinstance(fn, ast.FunctionDef):
            continue
        desc = describe(fn)
        if desc is None:
            continue
        arg, many, plan = desc
        plans[fn.name] = plan
        slot = '.demand.' + str(len(ns))
        ns[slot] = lambda doc, p=plan, m=many: attempt(p, m, doc)
        call = ast.Call(ast.Name(slot, ast.Load()), [ast.Name(arg, ast.Load())], [])
        test = ast.Compare(ast.NamedExpr(ast.Name('.answer', ast.Store()), call),
                           [ast.IsNot()], [ast.Constant(None)])
        guard = ast.If(test, [ast.Return(ast.Name('.answer', ast.Load()))], [])
        fn.body.insert(0, ast.copy_location(guard, fn.body[0]))
    exec(compile(ast.fix_missing_locations(tree), path, 'exec', dont_inherit=True), ns)
    return ns, plans
