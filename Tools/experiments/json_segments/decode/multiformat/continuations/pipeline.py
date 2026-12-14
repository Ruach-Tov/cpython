"""Opt-in lowering for one ordinary, trusted, single-function Python source file."""
import ast
import json
import sys
from functools import partial, wraps

from unified import compile_plan

_loads, _dumps = json.loads, json.dumps
_decoder, _encoder = json._default_decoder, json._default_encoder


def require(ok):
    if not ok:
        raise ValueError('outside the JSON projection subset')


def lower(function):
    args = function.args
    require(not (args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg
                 or args.defaults or function.decorator_list or function.type_params))
    arg, = args.args
    stmt, = function.body
    require(isinstance(stmt, ast.Return) and arg.arg != 'json')

    def call(node, name):
        require(isinstance(node, ast.Call) and not node.keywords and
                isinstance(node.func, ast.Attribute) and node.func.attr == name and
                isinstance(node.func.value, ast.Name) and node.func.value.id == 'json')
        value, = node.args
        return value

    comp = call(stmt.value, 'dumps')
    require(isinstance(comp, ast.ListComp) and isinstance(comp.elt, ast.Dict))
    gen, = comp.generators
    require(not gen.is_async and isinstance(gen.target, ast.Name))
    doc = call(gen.iter, 'loads')
    require(isinstance(doc, ast.Name) and doc.id == arg.arg)

    def literal(node):
        require(isinstance(node, ast.Constant) and type(node.value) is str)
        return node.value

    def field(node):
        require(isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name)
                and node.value.id == gen.target.id)
        return literal(node.slice)

    fields = {}

    def expr(node, test=False):
        if isinstance(node, ast.Subscript):
            name = field(node)
            return fields.setdefault(name, 'v%d' % len(fields))
        if test and isinstance(node, ast.BoolOp):
            sep = ' and ' if isinstance(node.op, ast.And) else ' or '
            return '(' + sep.join(expr(v, True) for v in node.values) + ')'
        if test and isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return '(not ' + expr(node.operand, True) + ')'
        ops = {ast.Add: '+', ast.Sub: '-', ast.Mult: '*'}
        require(not test and isinstance(node, ast.BinOp) and type(node.op) in ops)
        return '(' + expr(node.left) + ops[type(node.op)] + expr(node.right) + ')'

    first, second = map(literal, comp.elt.keys)
    text, number = comp.elt.values
    require(first != second and isinstance(number, ast.BinOp))
    formula = expr(number)
    condition = ' and '.join(expr(v, True) for v in gen.ifs)
    program = compile_plan({v: (k,) for k, v in fields.items()}, formula,
                           where=condition or None).program
    spec = field(text), '{' + _dumps(first) + ': ', ', ' + _dumps(second) + ': '
    decoder = json.JSONDecoder()
    decoder.scan_once = partial(decoder.scan_once, _demand=program, _render=spec)
    return decoder.decode


def compile_source(source):
    """Like exec, accepts only trusted Python. Both paths use the same AST."""
    tree = ast.parse(source)
    node, = tree.body
    require(isinstance(node, ast.FunctionDef) and node.name != 'json')
    namespace = {'json': json}
    exec(compile(tree, '<projection>', 'exec'), namespace)
    original = namespace[node.name]
    try:
        native = lower(node)
    except (ValueError, NotImplementedError):
        return original

    @wraps(original)
    def transform(*args, **kwargs):
        if (len(args) == 1 and not kwargs and type(args[0]) is str
                and not args[0].startswith('\ufeff') and namespace.get('json') is json
                and json.loads is _loads and json.dumps is _dumps
                and json._default_decoder is _decoder and json._default_encoder is _encoder
                and not sys.gettrace() and not sys.getprofile()):
            try:
                result = native(args[0])
            except (NotImplementedError, ValueError, RecursionError):
                pass
            else:
                if result is not NotImplemented:
                    return result
        return original(*args, **kwargs)

    transform.native = native
    return transform
